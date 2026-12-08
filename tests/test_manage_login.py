"""Signed-in users can propose restaurant changes; applying them requires votes."""
import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

import pytest

from app import web
from app.auth.sessions import COOKIE_NAME


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("TRUSTED_VOTER_IDS", "1")
    calls = []
    monkeypatch.setattr(web.restaurant_admin, "bootstrap", lambda search, deleted: calls.append("bootstrap") or {"restaurants": []})
    monkeypatch.setattr(web.restaurant_changes, "propose", lambda action, payload, user: calls.append((action, user["id"])) or {"applied": False})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), web.WebHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1], calls
    httpd.shutdown()
    httpd.server_close()


def request(port, method, path, cookie=None, body=None, extra_headers=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Host": f"localhost:{port}"}
    headers.update(extra_headers or {})
    if cookie:
        headers["Cookie"] = f"{COOKIE_NAME}={cookie}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers.update({"Content-Type": "application/json", "Content-Length": str(len(data))})
    connection.request(method, path, body=data, headers=headers)
    response = connection.getresponse()
    status, answer = response.status, json.loads(response.read() or b"{}")
    connection.close()
    return status, answer


def test_guests_cannot_open_or_change_restaurants(server):
    port, calls = server
    status, answer = request(port, "GET", "/api/manage/bootstrap")
    assert status == 401 and answer["error"] == "Please log in to manage restaurants."
    status, _ = request(port, "POST", "/api/manage/restaurants/add", body={"name": "Sneaky"})
    assert status == 401
    status, _ = request(port, "POST", "/api/manage/restaurants/update", cookie="made-up-token", body={"id": "x"})
    assert status == 401
    assert calls == []


@pytest.mark.parametrize("query", ["", "?path=manage%2Frestaurants%2Fadd"])
def test_logged_in_users_can_use_manage_restaurant(server, query):
    port, calls = server
    token = web._sessions.create({"id": 1, "username": "krit"})
    try:
        assert request(port, "GET", "/api/manage/bootstrap", cookie=token)[0] == 200
        assert request(port, "POST", "/api/manage/restaurants/add" + query, cookie=token, body={"name": "Shop"})[0] == 200
        assert calls == ["bootstrap", ("add", 1)]
    finally:
        web._sessions.delete(token)


@pytest.mark.parametrize("hosted,user,expected", [
    (False, None, False),
    (False, {"id": 2, "username": "member"}, False),
    (False, {"id": 1, "username": "owner"}, True),
    (True, None, False),
    (True, {"id": 2, "username": "member"}, False),
    (True, {"id": 1, "username": "owner"}, True),
])
def test_management_capability_requires_approval_in_both_modes(monkeypatch, hosted, user, expected):
    from types import SimpleNamespace
    monkeypatch.setattr(web, "_hosted_database", lambda: hosted)
    monkeypatch.setenv("ADMIN_USERNAMES", "owner")
    monkeypatch.setenv("TRUSTED_VOTER_IDS", "1")
    monkeypatch.setattr(web, "_sessions", SimpleNamespace(get=lambda token: user))
    monkeypatch.setattr(web, "_accounts", lambda: SimpleNamespace(repository=SimpleNamespace(persistent=hosted)))
    assert web._me_response("session")["can_manage"] is expected


def test_manage_login_returns_service_unavailable_when_sessions_fail(server, monkeypatch):
    from types import SimpleNamespace
    def unavailable(token):
        raise OSError("database unavailable")
    monkeypatch.setattr(web, "_sessions", SimpleNamespace(get=unavailable))
    port, calls = server
    status, answer = request(port, "GET", "/api/manage/bootstrap")
    assert status == 503 and answer["error"] == "Accounts are unavailable right now."
    assert calls == []


def test_proposal_expiry_cron_requires_secret_and_expires(server, monkeypatch):
    port, _ = server
    monkeypatch.delenv("CRON_SECRET", raising=False)
    status, answer = request(port, "GET", "/api/cron/expire-proposals")
    assert status == 503 and answer["error"] == "Proposal expiry is not configured."

    monkeypatch.setenv("CRON_SECRET", "test-cron-secret")
    monkeypatch.setattr(web.restaurant_changes, "expire", lambda: 3)
    status, answer = request(port, "GET", "/api/cron/expire-proposals")
    assert status == 401 and answer["error"] == "Unauthorized."
    status, answer = request(
        port, "GET", "/api/cron/expire-proposals",
        extra_headers={"Authorization": "Bearer test-cron-secret"})
    assert status == 200 and answer == {"expired": 3}


def test_vercel_query_parameters_preserve_map_and_auth_post_routes(server, monkeypatch):
    from types import SimpleNamespace
    from app.auth.accounts import AccountService
    from app.auth.memory_users import MemoryUserRepository
    port, _ = server
    monkeypatch.setattr(web, "map_service", lambda: SimpleNamespace(matches=lambda payload: {"received": payload}))
    accounts = AccountService(MemoryUserRepository())
    monkeypatch.setattr(web, "_accounts", lambda: accounts)
    status, body = request(port, "POST", "/api/map/matches?path=map%2Fmatches", body={"max_price": 100})
    assert status == 200 and body == {"received": {"max_price": 100}}
    status, body = request(port, "POST", "/api/auth/login?path=auth%2Flogin", body={"username": "missing_user", "password": "wrong_password"})
    assert status == 401  # Correct auth route, not a routing 404.
