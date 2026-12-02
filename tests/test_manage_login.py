"""Manage Restaurant changes menus directly, so only logged-in users may use it."""
import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

import pytest

from app import web
from app.auth.sessions import COOKIE_NAME


@pytest.fixture
def server(monkeypatch):
    calls = []
    monkeypatch.setattr(web.restaurant_admin, "bootstrap", lambda search, deleted: calls.append("bootstrap") or {"restaurants": []})
    monkeypatch.setattr(web.restaurant_admin, "mutate", lambda action, payload: calls.append(action) or {"name": "Shop"})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), web.WebHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1], calls
    httpd.shutdown()
    httpd.server_close()


def request(port, method, path, cookie=None, body=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Host": f"localhost:{port}"}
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


def test_logged_in_users_can_use_manage_restaurant(server):
    port, calls = server
    token = web._sessions.create({"id": 1, "username": "krit"})
    try:
        assert request(port, "GET", "/api/manage/bootstrap", cookie=token)[0] == 200
        assert request(port, "POST", "/api/manage/restaurants/add", cookie=token, body={"name": "Shop"})[0] == 200
        assert calls == ["bootstrap", "add"]
    finally:
        web._sessions.delete(token)
