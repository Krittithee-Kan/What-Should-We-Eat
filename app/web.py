"""Dependency-free web adapter over the existing Python application logic."""

import json
import hmac
import logging
import os
import random
import sqlite3
import threading
from http.cookies import CookieError, SimpleCookie
from urllib.parse import urlsplit, parse_qs
from app.map.service import service as map_service
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.data.storage import (
    add_restaurant,
    delete_restaurant,
    load_restaurants,
    save_restaurants,
)
from app.logic.web import (
    bootstrap_response,
    filtered_selection_response,
    match_response,
    restaurant_from_form,
    restaurants_response,
    surprise_response,
)
from app.logic.price_range import PriceRangeError
from app.logic.manage import InvalidForm
from app.data import restaurant_admin
from app.data import restaurant_changes
from app.auth.accounts import AccountError, AccountService
from app.auth.memory_users import MemoryUserRepository
from app.auth.sessions import COOKIE_NAME, SESSION_SECONDS, SessionStore
from app.auth.postgres_sessions import PostgresSessionStore
from app.auth.postgres_attempts import PostgresAttempts
from app.auth.request_source import login_source
from app.auth.voters import can_vote, VotingPermissionError
from app.data import cloud_postgres
from app.data import postgres_catalog
from app.data.postgres_users import PostgresUserRepository
from app.data.memory_reviews import MemoryReviewRepository
from app.data.postgres_reviews import PostgresReviewRepository
from app.logic.reviews import ReviewError, ReviewService
from app.data.memory_reports import MemoryReportRepository
from app.data.postgres_reports import PostgresReportRepository
from app.logic.reports import ReportError, ReportService


WEB_ROOT = Path(__file__).resolve().parents[1] / "web"
HOST = "127.0.0.1"


_store = {"restaurants": None, "message": None}
_store_lock = threading.Lock()


def _restaurants():
    with _store_lock:
        if _store["restaurants"] is None:
            _store["restaurants"], _store["message"] = load_restaurants()
        return _store["restaurants"]


def _add_response(payload):
    _restaurants()
    with _store_lock:
        updated, errors = add_restaurant(
            _store["restaurants"],
            restaurant_from_form(payload),
        )
        if errors:
            return 400, {"errors": errors}
        save_restaurants(updated)
        _store["restaurants"] = updated
        return 200, {"added": updated[-1]["id"], "name": updated[-1]["name"]}


_auth = {"accounts": None}
_auth_lock = threading.Lock()
_sessions = PostgresSessionStore() if cloud_postgres.configured() or os.environ.get("VERCEL") else SessionStore()


def _accounts():
    with _auth_lock:
        if _auth["accounts"] is None:
            if os.environ.get("VERCEL") and not cloud_postgres.configured():
                raise OSError("The hosted database is not configured.")
            repository = (PostgresUserRepository() if postgres_catalog.configured()
                          else MemoryUserRepository())
            _auth["accounts"] = AccountService(
                repository, attempts=PostgresAttempts() if cloud_postgres.configured() else None)
        return _auth["accounts"]


def _session_cookie(token):
    return (f"{COOKIE_NAME}={token}; HttpOnly; SameSite=Lax; Path=/; "
            f"Max-Age={SESSION_SECONDS}" + ("; Secure" if os.environ.get("VERCEL") else ""))


def _expired_cookie():
    return (f"{COOKIE_NAME}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
            + ("; Secure" if os.environ.get("VERCEL") else ""))


_reviews_state = {"service": None}


def _restaurant_in_map(restaurant_id):
    return restaurant_id in map_service().catalog.rows


def _restaurant_name_in_map(restaurant_id):
    row = map_service().catalog.rows.get(restaurant_id)
    return row.get("name") if row else None


def _reviews():
    with _auth_lock:
        if _reviews_state["service"] is None:
            use_database = postgres_catalog.configured() and not os.environ.get("MAP_DATA_PATH")
            repository = (PostgresReviewRepository() if use_database
                          else MemoryReviewRepository(restaurant_exists=_restaurant_in_map,
                                                      restaurant_name=_restaurant_name_in_map))
            _reviews_state["service"] = ReviewService(repository)
        return _reviews_state["service"]


_reports_state = {"service": None}


def _menu_in_map(restaurant_id):
    row = map_service().catalog.rows.get(restaurant_id)
    if row is None:
        return None
    return [{"id": item["id"], "name": item["name"], "variant": item.get("variant"),
             "price_thb": item.get("listed_price_thb")} for item in row.get("menu_items", [])]


def _reports():
    with _auth_lock:
        if _reports_state["service"] is None:
            use_database = postgres_catalog.configured() and not os.environ.get("MAP_DATA_PATH")
            repository = (PostgresReportRepository() if use_database
                          else MemoryReportRepository(menu_for=_menu_in_map))
            _reports_state["service"] = ReportService(repository, menu_for=_menu_in_map)
        return _reports_state["service"]


def _me_response(token):
    user = _sessions.get(token)
    return {
        "user": user,
        "accounts_saved": _accounts().repository.persistent,
        "can_manage": can_vote(user),
    }


def _hosted_database():
    return cloud_postgres.configured() or bool(os.environ.get("VERCEL"))


def _delete_response(payload):
    restaurant_id = payload.get("id")
    if not isinstance(restaurant_id, str):
        return 400, {"error": "A restaurant id is required"}
    _restaurants()
    with _store_lock:
        updated = delete_restaurant(_store["restaurants"], restaurant_id)
        if len(updated) == len(_store["restaurants"]):
            return 404, {"error": "Restaurant not found"}
        save_restaurants(updated)
        _store["restaurants"] = updated
        return 200, {"deleted": restaurant_id}


class WebHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _send_json(self, status, payload, cookie=None):
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(content)

    def _read_json(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length == 0:
            return {}
        return json.loads(self.rfile.read(content_length).decode("utf-8"))

    def _session_token(self):
        try:
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        morsel = cookies.get(COOKIE_NAME)
        return morsel.value if morsel else None

    def _can_manage(self):
        if _hosted_database():
            try:
                return can_vote(_sessions.get(self._session_token()))
            except OSError:
                return False
        return urlsplit('http://' + self.headers.get('Host', '')).hostname in {'localhost', '127.0.0.1', '::1'}

    def _same_origin(self):
        scheme = 'https' if os.environ.get('VERCEL') else 'http'
        origin = self.headers.get('Origin')
        return (self.headers.get('Sec-Fetch-Site') != 'cross-site'
                and (not origin or origin == scheme + '://' + self.headers.get('Host', '')))

    def _require_login_for_manage(self):
        """Guests get 401; signed-in accounts need the owner's voting approval."""
        try:
            user = _sessions.get(self._session_token())
            if user:
                if can_vote(user):
                    return True
                self._send_json(403, {"error": "Only owner-approved accounts can manage restaurants."})
                return False
        except OSError:
            self._send_json(503, {"error": "Accounts are unavailable right now."})
            return False
        self._send_json(401, {"error": "Please log in to manage restaurants."})
        return False

    def _handle_auth_post(self):
        try:
            payload = self._read_json()
            if not isinstance(payload, dict):
                raise ValueError("Request must be a JSON object")
            if self.path == "/api/auth/logout":
                _sessions.delete(self._session_token())
                self._send_json(200, {"user": None}, _expired_cookie())
                return
            if self.path == "/api/auth/signup":
                user = _accounts().sign_up(payload.get("username"), payload.get("password"))
            elif self.path == "/api/auth/login":
                user = _accounts().log_in(payload.get("username"), payload.get("password"),
                                         source=login_source(self.headers, self.client_address))
            else:
                self._send_json(404, {"error": "Not found"})
                return
            _sessions.delete(self._session_token())
            token = _sessions.create(user)
            self._send_json(200, {"user": user}, _session_cookie(token))
        except AccountError as error:
            self._send_json(error.status, {"error": str(error)})
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "Please send a username and a password."})
        except OSError:
            self._send_json(503, {"error": "Accounts are unavailable right now. Is the database running?"})

    def _handle_review_post(self):
        try:
            payload = self._read_json()
            if not isinstance(payload, dict):
                raise ReviewError("Request must be a JSON object")
            user = _sessions.get(self._session_token())
            service = _reviews()
            if user and hasattr(service.repository, "remember_username"):
                service.repository.remember_username(user["id"], user["username"])
            if self.path == "/api/reviews/save":
                response = service.save(payload.get("restaurant_id"), user,
                                        payload.get("rating"), payload.get("comment"))
            elif self.path == "/api/reviews/delete":
                response = service.delete(payload.get("restaurant_id"), user)
            else:
                self._send_json(404, {"error": "Not found"})
                return
            self._send_json(200, response)
        except ReviewError as error:
            self._send_json(error.status, {"error": str(error)})
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Request must be JSON"})
        except (OSError, sqlite3.Error):
            self._send_json(503, {"error": "Reviews are unavailable right now. Please try again."})

    def _handle_report_post(self):
        try:
            payload = self._read_json()
            if not isinstance(payload, dict):
                raise ReportError("Request must be a JSON object")
            user = _sessions.get(self._session_token())
            service = _reports()
            restaurant_id = payload.get("restaurant_id")
            if self.path == "/api/reports/submit":
                response = service.submit(restaurant_id, user, payload)
            elif self.path == "/api/reports/confirm":
                response = service.confirm(restaurant_id, user, payload.get("report_id"))
            elif self.path == "/api/reports/withdraw":
                response = service.withdraw(restaurant_id, user, payload.get("report_id"))
            else:
                self._send_json(404, {"error": "Not found"})
                return
            self._send_json(200, response)
        except (ReportError, VotingPermissionError) as error:
            self._send_json(error.status, {"error": str(error)})
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Request must be JSON"})
        except (OSError, ValueError):
            self._send_json(503, {"error": "Menu reports are unavailable right now. Please try again."})

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/cron/expire-proposals":
            secret = os.environ.get("CRON_SECRET", "")
            if not secret:
                self._send_json(503, {"error": "Proposal expiry is not configured."})
                return
            if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + secret):
                self._send_json(401, {"error": "Unauthorized."})
                return
            try:
                expired = restaurant_changes.expire()
            except (OSError, ValueError):
                self._send_json(503, {"error": "Proposal expiry is temporarily unavailable."})
                return
            self._send_json(200, {"expired": expired})
            return
        if url.path == "/api/reports":
            try:
                user = _sessions.get(self._session_token())
                restaurant_id = parse_qs(url.query).get("restaurant_id", [None])[0]
                self._send_json(200, _reports().list(restaurant_id, user))
            except ReportError as error:
                self._send_json(error.status, {"error": str(error)})
            except (OSError, ValueError):
                self._send_json(503, {"error": "Menu reports are unavailable right now. Please try again."})
            return
        if url.path == "/api/reviews/mine":
            try:
                self._send_json(200, _reviews().mine(_sessions.get(self._session_token())))
            except ReviewError as error:
                self._send_json(error.status, {"error": str(error)})
            except (OSError, sqlite3.Error):
                self._send_json(503, {"error": "Reviews are unavailable right now. Please try again."})
            return
        if url.path == "/api/reviews":
            try:
                user = _sessions.get(self._session_token())
                restaurant_id = parse_qs(url.query).get("restaurant_id", [None])[0]
                self._send_json(200, _reviews().list(restaurant_id, user))
            except ReviewError as error:
                self._send_json(error.status, {"error": str(error)})
            except (OSError, sqlite3.Error):
                self._send_json(503, {"error": "Reviews are unavailable right now. Please try again."})
            return
        if url.path.startswith('/api/manage/'):
            if not self._require_login_for_manage():
                return
            if not self._can_manage():
                self._send_json(403, {'error': 'Use the restaurant editor on this site.'})
                return
            try:
                if url.path == '/api/manage/bootstrap':
                    query = parse_qs(url.query)
                    response = restaurant_admin.bootstrap(query.get('search', [''])[0], query.get('deleted', ['0'])[0] == '1')
                elif url.path == '/api/manage/restaurant':
                    response = restaurant_admin.detail(parse_qs(url.query).get('id', [None])[0])
                elif url.path == '/api/manage/changes':
                    response = restaurant_changes.pending(_sessions.get(self._session_token()))
                else:
                    self._send_json(404, {'error': 'Not found'})
                    return
                self._send_json(200, response)
            except restaurant_admin.NotFoundError as error:
                self._send_json(404, {'error': str(error)})
            except ValueError as error:
                self._send_json(400, {'error': str(error)})
            except OSError as error:
                self._send_json(503, {'error': str(error)})
            return
        if url.path == "/api/auth/me":
            try:
                self._send_json(200, _me_response(self._session_token()))
            except OSError:
                self._send_json(503, {"error": "Accounts are unavailable right now."})
            return
        if url.path == "/map.html":
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if url.path.startswith("/api/map/"):
            try:
                if url.path == "/api/map/bootstrap":
                    response = map_service().bootstrap()
                elif url.path == "/api/map/restaurant":
                    response = map_service().detail(parse_qs(url.query).get("id", [None])[0])
                else:
                    self._send_json(404, {"error": "Not found"})
                    return
                self._send_json(200, response)
            except (ValueError, TypeError, KeyError) as error:
                self._send_json(400, {"error": str(error)})
            except (OSError, sqlite3.Error):
                self._send_json(503, {"error": "Restaurant data is temporarily unavailable. Please try again."})
            return
        if self.path == "/api/bootstrap":
            self._send_json(
                200,
                bootstrap_response(_restaurants(), _store["message"]),
            )
            return
        if self.path == "/api/restaurants":
            self._send_json(200, restaurants_response(_restaurants()))
            return
        super().do_GET()

    def do_POST(self):
        # Vercel rewrites append routing query parameters to the original URL.
        # POST routes use JSON bodies; dispatch only on the URL path.
        self.path = urlsplit(self.path).path
        if _hosted_database():
            if not self._same_origin() or self.headers.get_content_type() != 'application/json':
                self._send_json(403, {'error': 'Send JSON requests from this site.'})
                return
            try:
                limit = 4096 if self.path.startswith('/api/auth/') else 4_000_000
                valid_length = 0 < int(self.headers.get('Content-Length', '0')) <= limit
            except ValueError:
                valid_length = False
            if not valid_length:
                self._send_json(413, {'error': 'Request body is too large or missing.'})
                return
            if self.path in {'/api/restaurants/add', '/api/restaurants/delete'}:
                self._send_json(403, {'error': 'Use the database restaurant editor.'})
                return
        if self.path.startswith("/api/reports/"):
            self._handle_report_post()
            return
        if self.path.startswith("/api/reviews/"):
            self._handle_review_post()
            return
        if self.path.startswith("/api/auth/"):
            self._handle_auth_post()
            return
        try:
            if urlsplit(self.path).path.startswith('/api/manage/'):
                # Approved users propose/vote; local requests must still be local.
                if not self._require_login_for_manage():
                    return
                if (self.headers.get_content_type() != 'application/json'
                        or not self._can_manage() or not self._same_origin()):
                    self._send_json(403, {'error': 'Use the restaurant editor on this site.'})
                    return
                if not 0 < int(self.headers.get('Content-Length', '0')) <= 4_000_000:
                    self._send_json(413, {'error': 'Restaurant data is too large or missing.'})
                    return
                user = _sessions.get(self._session_token())
                # Every change waits for votes from different logged-in users before it happens.
                if self.path == '/api/manage/changes/vote':
                    self._send_json(200, restaurant_changes.vote(self._read_json().get('change_id'), user))
                    return
                if self.path == '/api/manage/changes/withdraw':
                    self._send_json(200, restaurant_changes.withdraw(self._read_json().get('change_id'), user))
                    return
                actions = {'/api/manage/restaurants/add': 'add',
                           '/api/manage/restaurants/update': 'update',
                           '/api/manage/restaurants/delete': 'delete',
                           '/api/manage/restaurants/restore': 'restore'}
                action = actions.get(self.path)
                if action is None:
                    self._send_json(404, {'error': 'Not found'})
                    return
                self._send_json(200, restaurant_changes.propose(action, self._read_json(), user))
                return
            payload = self._read_json()
            if self.path.startswith("/api/map/"):
                actions = {"/api/map/matches": "matches", "/api/map/random": "pick",
                           "/api/map/spin": "spin",
                           "/api/map/surprise": "surprise"}
                action = actions.get(self.path)
                if action is None:
                    self._send_json(404, {"error": "Not found"})
                    return
                if not isinstance(payload, dict):
                    raise ValueError("Request must be a JSON object")
                response = getattr(map_service(), action)(payload)
            elif self.path == "/api/matches":
                response = match_response(_restaurants(), payload)
            elif self.path == "/api/spin":
                response = filtered_selection_response(
                    _restaurants(),
                    payload,
                    random.random(),
                )
            elif self.path == "/api/surprise":
                response = surprise_response(
                    _restaurants(),
                    random.random(),
                    random.random(),
                )
            elif self.path == "/api/restaurants/add":
                self._send_json(*_add_response(payload))
                return
            elif self.path == "/api/restaurants/delete":
                self._send_json(*_delete_response(payload))
                return
            else:
                self._send_json(404, {"error": "Not found"})
                return
            self._send_json(200, response)
        except VotingPermissionError as error:
            self._send_json(error.status, {'error': str(error)})
        except InvalidForm as error:
            self._send_json(400, {'errors': error.errors})
        except restaurant_admin.ConflictError as error:
            self._send_json(409, {'error': str(error)})
        except restaurant_admin.NotFoundError as error:
            self._send_json(404, {'error': str(error)})
        except PriceRangeError as error:
            self._send_json(400, {"error": str(error), "field": "price_range"})
        except (AttributeError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {"error": str(error)})
        except (OSError, sqlite3.Error):
            if self.path.startswith('/api/manage/'):
                self._send_json(503, {'error': 'Restaurant management is temporarily unavailable. Please try again.'})
            elif self.path.startswith("/api/map/"):
                self._send_json(503, {"error": "Local map data is unavailable"})
            else:
                self._send_json(500, {"error": "The restaurant list could not be saved"})


def _expire_proposals_periodically(stop_event):
    while not stop_event.is_set():
        try:
            restaurant_changes.expire()
        except (OSError, ValueError):
            logging.getLogger(__name__).exception("Could not expire restaurant change proposals")
        if stop_event.wait(60):
            break


def run():
    port = int(os.environ.get("PORT", "5173"))
    server = ThreadingHTTPServer((HOST, port), WebHandler)
    stop_expiry = threading.Event()
    expiry_thread = None
    if not os.environ.get("MAP_DATA_PATH"):
        expiry_thread = threading.Thread(
            target=_expire_proposals_periodically, args=(stop_expiry,), daemon=True)
        expiry_thread.start()
    print(f"What Should We Eat? running at http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_expiry.set()
        if expiry_thread:
            expiry_thread.join(timeout=2)
        server.server_close()


if __name__ == "__main__":
    run()
