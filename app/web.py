"""Dependency-free web adapter over the existing Python application logic."""

import json
import os
import random
import threading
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

    def _send_json(self, status, payload):
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def _read_json(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length == 0:
            return {}
        return json.loads(self.rfile.read(content_length).decode("utf-8"))

    def do_GET(self):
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
        try:
            payload = self._read_json()
            if self.path == "/api/matches":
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
        except PriceRangeError as error:
            self._send_json(400, {"error": str(error), "field": "price_range"})
        except (AttributeError, TypeError, ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {"error": str(error)})
        except OSError:
            self._send_json(500, {"error": "The restaurant list could not be saved"})


def run():
    port = int(os.environ.get("PORT", "5173"))
    server = ThreadingHTTPServer((HOST, port), WebHandler)
    print(f"What Should We Eat? running at http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
