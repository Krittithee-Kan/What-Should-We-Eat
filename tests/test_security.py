"""Regression checks for catalog approval, targeted lockouts and frame policy."""
import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock

import pytest

from app import web
from app.auth.accounts import AccountError, AccountService, AuthenticationError, TooManyAttemptsError
from app.auth.memory_users import MemoryUserRepository
from app.auth.request_source import login_source
from app.auth.sessions import COOKIE_NAME, SessionStore
from app.auth.voters import VotingPermissionError, can_vote
from app.data import restaurant_changes
from app.data.memory_reports import MemoryReportRepository
from app.logic.reports import ReportService


def test_five_new_accounts_cannot_self_approve_catalog_changes(monkeypatch):
    monkeypatch.delenv("TRUSTED_VOTER_IDS", raising=False)
    accounts = AccountService(MemoryUserRepository())
    users = [accounts.sign_up(f"member_{i}", "test-password") for i in range(5)]
    menu = [{"id": "m1", "name": "Rice", "price_thb": 50}]
    apply = Mock(return_value=True)
    repository = MemoryReportRepository(lambda rid: menu, apply=apply)
    reports = ReportService(repository, lambda rid: menu)
    query = Mock()
    monkeypatch.setattr(restaurant_changes, "query", query)
    for user in users:
        assert not can_vote(user)
        with pytest.raises(VotingPermissionError):
            reports.submit("r1", user, {"kind": "price_change", "menu_item_id": "m1", "price": 99})
        with pytest.raises(VotingPermissionError):
            reports.confirm("r1", user, 1)
        with pytest.raises(VotingPermissionError):
            restaurant_changes.propose("delete", {"id": "r1", "revision": "test"}, user)
        with pytest.raises(VotingPermissionError):
            restaurant_changes.vote(1, user)
        with pytest.raises(VotingPermissionError):
            restaurant_changes.pending(user)
    assert repository.list_for("r1") == []
    apply.assert_not_called()
    query.assert_not_called()


def test_voting_grant_uses_existing_id_not_claimable_username(monkeypatch):
    monkeypatch.setenv("TRUSTED_VOTER_IDS", " 7, 9 ")
    assert can_vote({"id": 7, "username": "member"})
    assert not can_vote({"id": 8, "username": "owner"})
    for user in (None, {}, {"id": True}, {"id": "7"}, {"id": -7}):
        assert not can_vote(user)
    monkeypatch.setenv("TRUSTED_VOTER_IDS", "*")
    assert not can_vote({"id": 7})


def test_lockout_isolated_by_source_and_expires():
    now = [1000.0]
    accounts = AccountService(MemoryUserRepository(), clock=lambda: now[0])
    accounts.sign_up("victim", "correct-password")
    for _ in range(5):
        with pytest.raises(AuthenticationError):
            accounts.log_in("victim", "wrong", source="192.0.2.1")
    with pytest.raises(TooManyAttemptsError):
        accounts.log_in("victim", "correct-password", source="192.0.2.1")
    assert accounts.log_in("victim", "correct-password", source="192.0.2.2")["username"] == "victim"
    # Success elsewhere cannot clear the abusive source's bucket.
    with pytest.raises(TooManyAttemptsError):
        accounts.log_in("victim", "correct-password", source="192.0.2.1")
    now[0] += 61
    assert accounts.log_in("victim", "correct-password", source="192.0.2.1")


def test_hosted_attempt_store_receives_source_scoped_keys():
    attempts = Mock()
    accounts = AccountService(MemoryUserRepository(), attempts=attempts)
    accounts.sign_up("victim", "correct-password")
    for source in ("192.0.2.1", "192.0.2.2"):
        with pytest.raises(AuthenticationError):
            accounts.log_in("victim", "wrong", source=source)
    keys = [call.args[0] for call in attempts.check.call_args_list]
    assert len(set(keys)) == 2 and all(key.startswith("login-v2:") for key in keys)
    assert [call.args[0] for call in attempts.fail.call_args_list] == keys
    accounts.log_in("victim", "correct-password", source="192.0.2.2")
    attempts.clear.assert_called_once_with(keys[1])


@pytest.mark.parametrize("password", ["", "x" * 129, "x" * 10000, None])
def test_invalid_login_password_size_never_reaches_hasher(monkeypatch, password):
    verifier = Mock()
    monkeypatch.setattr("app.auth.accounts.verify_password", verifier)
    with pytest.raises(AuthenticationError):
        AccountService(MemoryUserRepository()).log_in("member", password, source="192.0.2.1")
    verifier.assert_not_called()


def test_forwarding_headers_are_ignored_outside_vercel(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    headers = {"X-Forwarded-For": "192.0.2.99", "X-Vercel-Forwarded-For": "192.0.2.98"}
    assert login_source(headers, ("192.0.2.1", 1234)) == "192.0.2.1"
    assert login_source({}, ("::ffff:192.0.2.1", 1234)) == "192.0.2.1"


def test_vercel_uses_single_valid_platform_ip(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    assert login_source({"X-Vercel-Forwarded-For": "2001:db8::1", "X-Forwarded-For": "spoof"},
                        ("127.0.0.1", 1)) == "2001:db8::1"
    for value in ("", "invalid", "192.0.2.1, 192.0.2.2"):
        with pytest.raises(AccountError):
            login_source({"X-Vercel-Forwarded-For": value}, ("127.0.0.1", 1))


@pytest.fixture
def http_server(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setattr(web, "_hosted_database", lambda: False)
    monkeypatch.setattr(web, "_sessions", SessionStore())
    monkeypatch.setenv("TRUSTED_VOTER_IDS", "1")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), web.WebHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_port
    httpd.shutdown()
    httpd.server_close()
    thread.join()


def http(port, path, body=None, token=None, extra=None):
    headers = {"Content-Type": "application/json", **(extra or {})}
    if token:
        headers["Cookie"] = f"{COOKIE_NAME}={token}"
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request("GET" if body is None else "POST", path,
                       None if body is None else json.dumps(body), headers)
    response = connection.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    connection.close()
    return result


@pytest.mark.parametrize("path", ["/api/manage/restaurants/add", "/api/manage/changes/vote",
                                   "/api/reports/submit", "/api/reports/confirm"])
def test_http_cannot_forge_approved_identity(http_server, monkeypatch, path):
    token = web._sessions.create({"id": 2, "username": "member"})
    menu_for = lambda rid: [{"id": "m1", "name": "Rice", "price_thb": 50}]
    reports = ReportService(MemoryReportRepository(menu_for), menu_for)
    monkeypatch.setattr(web, "_reports", lambda: reports)
    body = {"user_id": 1, "user": {"id": 1}, "can_vote": True, "restaurant_id": "r1",
            "kind": "price_change", "menu_item_id": "m1", "price": 99, "report_id": 1, "change_id": 1}
    assert http(http_server, path, body, token)[0] == 403


@pytest.mark.parametrize("path", ["/", "/login.html", "/api/manage/bootstrap", "/missing-page"])
def test_all_python_responses_deny_framing(http_server, path):
    _, headers, _ = http(http_server, path)
    assert headers["Content-Security-Policy"] == "frame-ancestors 'none'"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_vercel_static_routes_have_frame_policy():
    config = json.loads((Path(__file__).resolve().parents[1] / "vercel.json").read_text())
    entry = next(item for item in config["headers"] if item["source"] == "/(.*)")
    headers = {item["key"]: item["value"] for item in entry["headers"]}
    assert headers["Content-Security-Policy"] == "frame-ancestors 'none'"
    assert headers["X-Frame-Options"] == "DENY"


def test_hosted_auth_body_limit_rejects_before_account_access(http_server, monkeypatch):
    monkeypatch.setattr(web, "_hosted_database", lambda: True)
    accounts = Mock()
    monkeypatch.setattr(web, "_accounts", accounts)
    assert http(http_server, "/api/auth/login", {"username": "member", "password": "x" * 5000})[0] == 413
    accounts.assert_not_called()


def test_http_login_supplies_source_to_account_service(http_server, monkeypatch):
    accounts = Mock()
    accounts.log_in.side_effect = AuthenticationError("Wrong username or password.")
    monkeypatch.setattr(web, "_accounts", lambda: accounts)
    assert http(http_server, "/api/auth/login", {"username": "member", "password": "wrong"},
                extra={"X-Forwarded-For": "192.0.2.99"})[0] == 401
    accounts.log_in.assert_called_once_with("member", "wrong", source="127.0.0.1")
