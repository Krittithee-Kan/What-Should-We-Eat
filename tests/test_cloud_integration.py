"""Opt-in: WSWE_TEST_DATABASE_URL must point to a disposable wswe_test_* database."""
import http.client
import hashlib
import json
import os
import secrets
import subprocess
import sys
from datetime import timedelta
from urllib.parse import urlsplit, urlencode

import pytest

from app.auth.accounts import AccountService, AuthenticationError, TooManyAttemptsError
from app.auth.postgres_attempts import PostgresAttempts
from app.auth.postgres_sessions import PostgresSessionStore, token_hash
from app.data import cloud_postgres, postgres_catalog
from app.data.postgres_users import PostgresUserRepository
from database.cloud_setup import initialize, schema_sql

URL = os.environ.get("WSWE_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="No disposable cloud test database configured")


@pytest.fixture(scope="module")
def database():
    assert urlsplit(URL).path.startswith("/wswe_test_"), "Refusing to test against a non-test database"
    counts = initialize(URL)
    assert counts[:2] == (470, 2188)
    return URL


@pytest.fixture
def cloud(database, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database)
    monkeypatch.delenv("MAP_DATA_PATH", raising=False)
    return database


def username():
    return "test_" + secrets.token_hex(5)


def test_repeat_setup_preserves_edits_and_catalog(cloud):
    restaurant_id = cloud_postgres.query("SELECT min(id) FROM public.restaurants")
    original = cloud_postgres.query("SELECT name FROM public.restaurants WHERE id=%s", (restaurant_id,))
    cloud_postgres.query("UPDATE public.restaurants SET name='Retained edit' WHERE id=%s", (restaurant_id,))
    assert initialize(cloud)[:2] == (470, 2188)
    assert cloud_postgres.query("SELECT name FROM public.restaurants WHERE id=%s", (restaurant_id,)) == "Retained edit"
    cloud_postgres.query("UPDATE public.restaurants SET name=%s WHERE id=%s", (original, restaurant_id))
    rows = postgres_catalog.load_rows()
    assert len(rows) == 470
    assert sum(len(row["menu_items"]) for row in rows) == 2188


def test_sessions_cross_instances_expire_and_revoke(cloud):
    accounts = AccountService(PostgresUserRepository())
    user = accounts.sign_up(username(), "test_password_123")
    first, second = PostgresSessionStore(), PostgresSessionStore()
    token = first.create(user)
    assert second.get(token) == user
    stored = cloud_postgres.query("SELECT token_hash FROM public.app_sessions WHERE user_id=%s", (user["id"],))
    assert stored == token_hash(token) and stored != token
    second.delete(token)
    assert first.get(token) is None
    token = PostgresSessionStore(lifetime_seconds=-1).create(user)
    assert second.get(token) is None


def test_login_throttling_crosses_instances(cloud):
    first = AccountService(PostgresUserRepository(), attempts=PostgresAttempts())
    second = AccountService(PostgresUserRepository(), attempts=PostgresAttempts())
    name = username()
    first.sign_up(name, "test_password_123")
    for service in (first, second, first, second, first):
        with pytest.raises(AuthenticationError):
            service.log_in(name, "wrong_password", source="192.0.2.1")
    with pytest.raises(TooManyAttemptsError):
        second.log_in(name, "test_password_123", source="192.0.2.1")
    assert second.log_in(name, "test_password_123", source="192.0.2.2")["username"] == name
    key = "login-v2:" + hashlib.sha256(("192.0.2.1\0" + name).encode()).hexdigest()
    cloud_postgres.query("UPDATE public.login_attempts SET locked_until=now()-interval '1 second' WHERE username=%s", (key,))
    assert second.log_in(name, "test_password_123", source="192.0.2.1")["username"] == name


@pytest.fixture
def servers(cloud):
    accounts = AccountService(PostgresUserRepository())
    voters = [accounts.sign_up(username(), "test_password_123") for _ in range(5)]
    processes = []
    ports = []
    code = """from http.server import ThreadingHTTPServer
from api.index import handler
server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
print(server.server_port, flush=True)
server.serve_forever()
"""
    try:
        for _ in range(2):
            process = subprocess.Popen([sys.executable, "-u", "-c", code],
                env={**os.environ, "VERCEL": "1",
                     "TRUSTED_VOTER_IDS": ",".join(str(user["id"]) for user in voters)},
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            processes.append(process)
            ports.append(int(process.stdout.readline()))
        yield ports, voters
    finally:
        for process in processes:
            process.terminate()
            process.wait(timeout=10)


def request(port, path, payload=None, cookie=None, origin="https://food.vercel.app", host="food.vercel.app"):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    headers = {"Host": host, "Origin": origin, "X-Vercel-Forwarded-For": "192.0.2.10"}
    if cookie:
        headers["Cookie"] = cookie
    body = None
    if payload is not None:
        body = json.dumps(payload)
        headers["Content-Type"] = "application/json"
    # Match Vercel rewrites, which append the captured path as a query parameter.
    rewritten = path + ("&" if "?" in path else "?") + urlencode({"path": urlsplit(path).path.removeprefix("/api/")})
    connection.request("POST" if payload is not None else "GET", rewritten, body, headers)
    response = connection.getresponse()
    raw = response.read()
    result = (response.status, dict(response.getheaders()), json.loads(raw) if raw and "application/json" in response.getheader("Content-Type", "") else raw)
    connection.close()
    return result


def test_http_auth_reviews_reports_and_voting_across_processes(servers):
    (first, second), voters = servers
    admin = voters[0]["username"]
    status, _, bootstrap = request(first, "/api/map/bootstrap")
    assert status == 200 and bootstrap["count"] == 470
    assert request(first, "/")[0] == 200
    assert request(first, "/api/manage/bootstrap", host="localhost")[0] == 401
    status, headers, body = request(first, "/api/auth/login", {"username": admin, "password": "test_password_123"})
    assert status == 200, body
    assert "Secure" in headers["Set-Cookie"]
    cookie = headers["Set-Cookie"].split(";", 1)[0]
    status, _, me = request(second, "/api/auth/me", cookie=cookie)
    assert status == 200 and me["user"]["username"] == admin and me["can_manage"]
    assert request(second, "/api/manage/bootstrap", cookie=cookie)[0] == 200
    status, member_headers, _ = request(first, "/api/auth/login", {
        "username": voters[1]["username"], "password": "test_password_123"})
    assert status == 200
    member_cookie = member_headers["Set-Cookie"].split(";", 1)[0]
    status, _, member = request(second, "/api/auth/me", cookie=member_cookie)
    assert status == 200 and member["user"] and member["can_manage"]
    assert request(second, "/api/manage/bootstrap", cookie=member_cookie)[0] == 200
    assert request(second, "/api/manage/restaurants/add", {"name": "Incomplete proposal"}, member_cookie)[0] == 400
    status, unapproved_headers, _ = request(first, "/api/auth/signup", {
        "username": username(), "password": "test_password_123"})
    assert status == 200
    unapproved_cookie = unapproved_headers["Set-Cookie"].split(";", 1)[0]
    assert not request(second, "/api/auth/me", cookie=unapproved_cookie)[2]["can_manage"]
    assert request(second, "/api/manage/bootstrap", cookie=unapproved_cookie)[0] == 403
    assert request(second, "/api/reports/confirm", {
        "restaurant_id": "test", "report_id": 1}, unapproved_cookie)[0] == 403
    restaurant_id = cloud_postgres.query("SELECT min(id) FROM public.restaurants")
    status, _, body = request(first, "/api/reviews/save", {"restaurant_id": restaurant_id, "rating": 4, "comment": "Test ' quote; ทดสอบ"}, cookie)
    assert status == 200, body
    status, _, body = request(second, "/api/reviews/mine", cookie=cookie)
    assert status == 200 and "ทดสอบ" in json.dumps(body, ensure_ascii=False)
    status, _, body = request(second, "/api/reports?restaurant_id=" + restaurant_id, cookie=cookie)
    assert status == 200, body
    status, _, report = request(first, "/api/reports/submit", {
        "restaurant_id": restaurant_id, "kind": "new_dish", "dish": "Test dish " + admin,
        "price": 80, "category": "rice", "cuisine": "thai"}, cookie)
    assert status == 200, report
    status, _, reports = request(second, "/api/reports?restaurant_id=" + restaurant_id, cookie=cookie)
    assert status == 200 and admin in json.dumps(reports), reports
    status, _, detail = request(second, "/api/manage/restaurant?id=" + restaurant_id, cookie=cookie)
    assert status == 200
    original_name = detail["name"]
    changed_name = "Cloud editor verification " + admin
    detail["name"] = changed_name
    status, _, result = request(first, "/api/manage/restaurants/update", detail, cookie)
    assert status == 200, result
    assert result['applied'] is False and result['change']['votes'] == 1
    change_id = result['change']['change_id']
    legacy_payload = dict(detail, name=changed_name + " competing proposal")
    legacy_change_id = cloud_postgres.query(
        "INSERT INTO public.restaurant_change_proposals "
        "(restaurant_id, restaurant_name, action, payload, summary) "
        "VALUES (%s, %s, 'update', %s::jsonb, '[]'::jsonb) RETURNING id",
        (restaurant_id, original_name, json.dumps(legacy_payload)))
    assert request(second, "/api/manage/restaurant?id=" + restaurant_id, cookie=cookie)[2]['name'] == original_name
    vote_path = "/api/manage/changes/vote"
    status, _, duplicate = request(second, vote_path, {"change_id": change_id}, cookie)
    assert status == 200 and duplicate['change']['votes'] == 1 and not duplicate['applied']
    assert request(second, vote_path, {"change_id": change_id}, member_cookie)[2]['change']['votes'] == 2
    status, _, withdrawn = request(first, "/api/manage/changes/withdraw", {"change_id": change_id}, member_cookie)
    assert status == 200 and withdrawn['change']['votes'] == 1
    cookies = [cookie, member_cookie]
    for user in voters[2:]:
        status, h, _ = request(first, "/api/auth/login", {"username": user["username"], "password": "test_password_123"})
        assert status == 200
        cookies.append(h['Set-Cookie'].split(';', 1)[0])
    for index, voter in enumerate(cookies[1:], start=2):
        status, _, voted = request(second, vote_path, {"change_id": change_id}, voter)
        assert status == 200 and voted['change']['votes'] == index
        assert voted['applied'] is (index == 5)
        if index < 5:
            assert request(first, "/api/manage/restaurant?id=" + restaurant_id, cookie=cookie)[2]['name'] == original_name
    for voter in cookies:
        status, _, outdated = request(second, vote_path, {"change_id": legacy_change_id}, voter)
        assert status == 200 and not outdated['applied']
    assert outdated['change']['state'] == 'outdated'
    assert "restaurant had already changed" in outdated['message']
    status, _, updated = request(second, "/api/manage/restaurant?id=" + restaurant_id, cookie=cookie)
    assert status == 200 and updated["name"] == changed_name
    audit_count = cloud_postgres.query("SELECT count(*) FROM audit.restaurant_edits WHERE restaurant_id=%s", (restaurant_id,))
    assert request(first, vote_path, {"change_id": change_id}, member_cookie)[0] == 200
    assert cloud_postgres.query("SELECT count(*) FROM audit.restaurant_edits WHERE restaurant_id=%s", (restaurant_id,)) == audit_count
    assert request(first, "/api/manage/restaurants/update", detail, cookie)[0] == 409
    updated["name"] = original_name
    status, _, restoration = request(second, "/api/manage/restaurants/update", updated, cookie)
    assert status == 200 and not restoration['applied']
    for voter in cookies[1:]:
        assert request(first, vote_path, {"change_id": restoration['change']['change_id']}, voter)[0] == 200
    assert request(second, "/api/manage/restaurant?id=" + restaurant_id, cookie=cookie)[2]['name'] == original_name
    assert request(first, "/api/reviews/save", {"restaurant_id": restaurant_id, "rating": 3}, cookie, origin="https://evil.invalid")[0] == 403
    assert request(first, "/api/restaurants/add", {}, cookie)[0] == 403
    assert request(second, "/api/auth/logout", {}, cookie)[0] == 200
    status, _, me = request(first, "/api/auth/me", cookie=cookie)
    assert status == 200 and me["user"] is None and not me["can_manage"]
    assert request(first, "/api/manage/bootstrap", cookie=cookie)[0] == 401


def test_pending_delete_proposal_blocks_all_users_and_duplicate_actions(servers):
    (first, second), _ = servers
    restaurant_id = cloud_postgres.query(
        "SELECT id FROM public.restaurants WHERE name=%s AND active ORDER BY id LIMIT 1",
        ("1980 Slowbar Coffee",))
    assert restaurant_id
    cloud_postgres.query("DELETE FROM public.restaurant_change_proposals WHERE restaurant_id=%s",
                         (restaurant_id,))

    cookies = []
    for port in (first, second):
        status, headers, body = request(port, "/api/auth/signup", {
            "username": username(), "password": "test_password_123"})
        assert status == 200, body
        cookies.append(headers["Set-Cookie"].split(";", 1)[0])

    try:
        status, _, restaurant = request(
            first, "/api/manage/restaurant?id=" + restaurant_id, cookie=cookies[0])
        assert status == 200
        status, _, proposal = request(first, "/api/manage/restaurants/delete", {
            "id": restaurant_id, "revision": restaurant["revision"]}, cookies[0])
        assert status == 200 and not proposal["applied"]

        for port, cookie in zip((first, second), cookies):
            status, _, data = request(port, "/api/manage/bootstrap", cookie=cookie)
            assert status == 200
            row = next(item for item in data["restaurants"] if item["id"] == restaurant_id)
            assert row["has_pending_proposal"] is True

        message = ("There's an ongoing vote for this restaurant. Resolve it first before making "
                   "another proposal, or wait until the request expires.")
        changed = dict(restaurant, name=restaurant["name"] + " proposed edit")
        for action, payload in (
            ("update", changed),
            ("delete", {"id": restaurant_id, "revision": restaurant["revision"]}),
            ("restore", {"id": restaurant_id, "revision": restaurant["revision"]}),
        ):
            status, _, answer = request(second, "/api/manage/restaurants/" + action, payload, cookies[1])
            assert status == 409 and answer["error"] == message

        assert cloud_postgres.query(
            "SELECT count(*) FROM public.restaurant_change_proposals "
            "WHERE restaurant_id=%s AND status='pending'", (restaurant_id,)) == 1
    finally:
        cloud_postgres.query("DELETE FROM public.restaurant_change_proposals WHERE restaurant_id=%s",
                             (restaurant_id,))


def test_four_of_five_proposal_expires_and_unblocks_restaurant_actions(servers):
    (first, second), _ = servers
    restaurant_id = cloud_postgres.query(
        "SELECT id FROM public.restaurants WHERE name=%s AND active ORDER BY id LIMIT 1",
        ("1980 Slowbar Coffee",))
    assert restaurant_id
    cloud_postgres.query("DELETE FROM public.restaurant_change_proposals WHERE restaurant_id=%s",
                         (restaurant_id,))

    names = [username() for _ in range(5)]
    cookies = []
    proposal_id = None
    try:
        for name in names:
            status, headers, body = request(first, "/api/auth/signup", {
                "username": name, "password": "test_password_123"})
            assert status == 200, body
            cookies.append(headers["Set-Cookie"].split(";", 1)[0])

        status, _, restaurant = request(
            first, "/api/manage/restaurant?id=" + restaurant_id, cookie=cookies[0])
        assert status == 200
        status, _, proposal = request(first, "/api/manage/restaurants/delete", {
            "id": restaurant_id, "revision": restaurant["revision"]}, cookies[0])
        assert status == 200 and not proposal["applied"]
        proposal_id = proposal["change"]["change_id"]

        for cookie in cookies[1:4]:
            status, _, voted = request(
                second, "/api/manage/changes/vote", {"change_id": proposal_id}, cookie)
            assert status == 200 and voted["change"]["votes"] in (2, 3, 4)
        assert voted["change"]["votes"] == 4

        cloud_postgres.query(
            "UPDATE public.restaurant_change_proposals "
            "SET expires_at=clock_timestamp() - interval '1 second' WHERE id=%s",
            (proposal_id,))
        status, _, changes = request(
            second, "/api/manage/changes", cookie=cookies[4])
        assert status == 200
        assert not any(change["id"] == proposal_id for change in changes["pending"])
        expired = next(change for change in changes["recent"] if change["id"] == proposal_id)
        assert expired["status"] == "expired"
        assert expired["result"] == "7-day duration limit reached"

        status, _, catalog = request(
            first, "/api/manage/bootstrap", cookie=cookies[4])
        assert status == 200
        row = next(item for item in catalog["restaurants"] if item["id"] == restaurant_id)
        assert row["has_pending_proposal"] is False

        status, _, late_vote = request(
            second, "/api/manage/changes/vote", {"change_id": proposal_id}, cookies[4])
        assert status == 200 and late_vote["change"]["state"] == "expired"
        assert late_vote["applied"] is False
        assert late_vote["message"] == "not used — 7-day duration limit reached"

        status, _, late_withdrawal = request(
            second, "/api/manage/changes/withdraw", {"change_id": proposal_id}, cookies[1])
        assert status == 200 and late_withdrawal["change"]["state"] == "expired"
        assert late_withdrawal["change"]["votes"] == 4
        assert late_withdrawal["message"] == "not used — 7-day duration limit reached"

        changed = dict(restaurant, name=restaurant["name"] + " after expiry")
        status, _, replacement = request(
            second, "/api/manage/restaurants/update", changed, cookies[4])
        assert status == 200 and not replacement["applied"]
        assert replacement["change"]["change_id"] != proposal_id
    finally:
        cloud_postgres.query("DELETE FROM public.restaurant_change_proposals WHERE restaurant_id=%s",
                             (restaurant_id,))
        for name in names:
            cloud_postgres.query("DELETE FROM public.app_users WHERE username=%s", (name,))


def test_expiry_boundary_is_inclusive_and_processing_is_idempotent(cloud):
    proposal_id = cloud_postgres.query(
        "INSERT INTO public.restaurant_change_proposals "
        "(restaurant_id, restaurant_name, action, payload, summary, expires_at) "
        "VALUES ('expiry-boundary-test', 'Expiry boundary test', 'delete', '{}'::jsonb, "
        "'[]'::jsonb, clock_timestamp() + interval '1 day') RETURNING id")
    settled_ids = []
    try:
        settled = {}
        for status in ("applied", "outdated"):
            settled_ids.append(cloud_postgres.query(
                "INSERT INTO public.restaurant_change_proposals "
                "(restaurant_id, restaurant_name, action, payload, summary, status, result, expires_at) "
                "VALUES (%s, 'Already settled', 'delete', '{}'::jsonb, '[]'::jsonb, %s, "
                "'existing result', clock_timestamp() - interval '1 day') RETURNING id",
                ("settled-" + status, status)))
            settled[settled_ids[-1]] = status
        assert cloud_postgres.query("SELECT public.expire_restaurant_changes()") == 0
        assert cloud_postgres.query(
            "SELECT status FROM public.restaurant_change_proposals WHERE id=%s",
            (proposal_id,)) == "pending"

        cloud_postgres.query(
            "UPDATE public.restaurant_change_proposals SET expires_at=clock_timestamp() WHERE id=%s",
            (proposal_id,))
        assert cloud_postgres.query("SELECT public.expire_restaurant_changes()") == 1
        assert cloud_postgres.query("SELECT public.expire_restaurant_changes()") == 0
        assert cloud_postgres.query(
            "SELECT status FROM public.restaurant_change_proposals WHERE id=%s",
            (proposal_id,)) == "expired"
        for settled_id, expected_status in settled.items():
            assert cloud_postgres.query(
                "SELECT status || ':' || result FROM public.restaurant_change_proposals WHERE id=%s",
                (settled_id,)) == expected_status + ":existing result"
    finally:
        cloud_postgres.query("DELETE FROM public.restaurant_change_proposals WHERE id=%s",
                             (proposal_id,))
        for settled_id in settled_ids:
            cloud_postgres.query("DELETE FROM public.restaurant_change_proposals WHERE id=%s",
                                 (settled_id,))


def test_legacy_pending_proposal_gets_one_seven_day_migration_window(cloud):
    proposal_id = cloud_postgres.query(
        "INSERT INTO public.restaurant_change_proposals "
        "(restaurant_id, restaurant_name, action, payload, summary, created_at) "
        "VALUES ('expiry-migration-test', 'Expiry migration test', 'delete', '{}'::jsonb, "
        "'[]'::jsonb, clock_timestamp() - interval '30 days') RETURNING id")
    try:
        cloud_postgres.query(
            "DELETE FROM public.restaurant_change_proposals WHERE status='expired' AND id<>%s",
            (proposal_id,))
        cloud_postgres.query(
            "ALTER TABLE public.restaurant_change_proposals DROP COLUMN IF EXISTS expires_at")
        cloud_postgres.query(
            "ALTER TABLE public.restaurant_change_proposals "
            "DROP CONSTRAINT IF EXISTS restaurant_change_proposals_status_check")
        cloud_postgres.query(
            "ALTER TABLE public.restaurant_change_proposals "
            "ADD CONSTRAINT restaurant_change_proposals_status_check "
            "CHECK (status IN ('pending', 'applied', 'outdated'))")
        before = cloud_postgres.query("SELECT clock_timestamp()")
        with cloud_postgres.connect() as connection:
            connection.execute(schema_sql(), prepare=False)
        after = cloud_postgres.query("SELECT clock_timestamp()")
        expiry = cloud_postgres.query(
            "SELECT expires_at FROM public.restaurant_change_proposals WHERE id=%s",
            (proposal_id,))
        assert before + timedelta(days=7) <= expiry <= after + timedelta(days=7)

        with cloud_postgres.connect() as connection:
            connection.execute(schema_sql(), prepare=False)
        assert cloud_postgres.query(
            "SELECT expires_at FROM public.restaurant_change_proposals WHERE id=%s",
            (proposal_id,)) == expiry
    finally:
        with cloud_postgres.connect() as connection:
            connection.execute(schema_sql(), prepare=False)
        cloud_postgres.query("DELETE FROM public.restaurant_change_proposals WHERE id=%s",
                             (proposal_id,))
