"""Hosted boundary checks without a database or network connection."""
from types import SimpleNamespace

import pytest

from app.data import cloud_postgres, postgres_catalog
from app.data.postgres_users import PostgresUserRepository
from app.data.postgres_reviews import PostgresReviewRepository
from app.data.postgres_reports import PostgresReportRepository
from database.cloud_setup import schema_sql, seed_sql


def test_cloud_setup_has_no_local_database_or_cluster_role_dependency():
    sql = schema_sql()
    assert "CREATE ROLE" not in sql
    assert "wswe_app" not in sql
    assert "GRANT CONNECT ON DATABASE what_should_we_eat" not in sql
    assert "TO CURRENT_USER" in sql
    assert "ON CONFLICT DO NOTHING" in seed_sql()
    assert "CREATE OR REPLACE FUNCTION public.restaurant_change_action" in sql


def test_change_proposal_guard_serializes_pending_restaurant_proposals():
    sql = schema_sql()
    assert "pg_advisory_xact_lock(hashtext(rid))" in sql
    assert "WHERE restaurant_id = rid AND status = 'pending'" in sql


def test_change_proposals_have_idempotent_seven_day_expiry():
    sql = schema_sql()
    assert "ADD COLUMN IF NOT EXISTS expires_at" in sql
    assert "expires_at timestamptz NOT NULL DEFAULT (now() + interval '7 days')" in sql
    assert "WHERE status = 'pending' AND expires_at <= clock_timestamp()" in sql
    assert "result = '7-day duration limit reached'" in sql
    assert "status IN ('pending', 'applied', 'outdated', 'expired')" in sql
    assert sql.count("IF p.expires_at <= clock_timestamp() THEN") == 2


def test_hosted_connection_requires_encryption(monkeypatch):
    calls = []
    monkeypatch.setattr(cloud_postgres.psycopg, "connect", lambda **kw: calls.append(kw))
    cloud_postgres.connect("postgresql://user:password@example.invalid/db?sslmode=disable")
    assert calls[0]["sslmode"] == "require"
    cloud_postgres.connect("postgresql://user:password@example.invalid/db?sslmode=verify-full")
    assert calls[1]["sslmode"] == "verify-full"


def test_provider_errors_do_not_leak_credentials(monkeypatch):
    def unavailable():
        raise cloud_postgres.psycopg.OperationalError("secret connection string")
    monkeypatch.setattr(cloud_postgres, "connect", unavailable)
    with pytest.raises(OSError, match=r"^The database is temporarily unavailable\.$"):
        cloud_postgres.query("SELECT 1")


def test_value_placeholders_use_driver_parameters(monkeypatch):
    calls = []
    monkeypatch.setattr(cloud_postgres, "query", lambda *args: calls.append(args))
    values = {"username": "x'; DROP TABLE app_users; --"}
    cloud_postgres.query_template("SELECT :'username'::text", values)
    assert calls == [("SELECT %(username)s::text", values)]


def test_cloud_catalog_and_repositories_never_run_docker(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.invalid/db")
    def no_docker(*args, **kwargs):
        raise AssertionError("Cloud mode must not run Docker")
    monkeypatch.setattr(postgres_catalog.subprocess, "run", no_docker)
    monkeypatch.setattr(cloud_postgres, "query", lambda *args: [])
    assert postgres_catalog.configured()
    assert postgres_catalog.load_rows() == []
    assert PostgresUserRepository().find_by_username("cloud_user") is None
    assert PostgresReviewRepository().list_for("restaurant") == []
    assert PostgresReportRepository().list_for("restaurant") == []


def test_cloud_management_does_not_trust_a_localhost_header(monkeypatch):
    from app import web
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("ADMIN_USERNAMES", "owner")
    monkeypatch.setenv("TRUSTED_VOTER_IDS", "1")
    monkeypatch.setattr(web, "_sessions", SimpleNamespace(get=lambda token: None))
    request = web.WebHandler.__new__(web.WebHandler)
    request.headers = {"Host": "localhost"}
    assert not request._can_manage()
    monkeypatch.setattr(web, "_sessions", SimpleNamespace(get=lambda token: {"id": 2, "username": "member"}))
    assert not request._can_manage()
    monkeypatch.setattr(web, "_sessions", SimpleNamespace(get=lambda token: {"id": 1, "username": "owner"}))
    assert request._can_manage()


def test_vercel_cookies_are_secure(monkeypatch):
    from app import web
    monkeypatch.setenv("VERCEL", "1")
    assert "; Secure" in web._session_cookie("token")
    assert "; Secure" in web._expired_cookie()


def test_cross_origin_writes_are_refused(monkeypatch):
    from app import web
    monkeypatch.setenv("VERCEL", "1")
    request = web.WebHandler.__new__(web.WebHandler)
    request.headers = {"Host": "food.vercel.app", "Origin": "https://other.invalid"}
    assert not request._same_origin()
    request.headers["Origin"] = "https://food.vercel.app"
    assert request._same_origin()
    request.headers["Sec-Fetch-Site"] = "cross-site"
    assert not request._same_origin()


def test_cloud_setup_prefers_neon_direct_url(monkeypatch, capsys):
    from database import cloud_setup
    calls = []
    monkeypatch.setenv("DATABASE_URL", "pooled-test-url")
    monkeypatch.setenv("DATABASE_URL_UNPOOLED", "direct-test-url")
    monkeypatch.setattr("sys.argv", ["cloud_setup.py"])
    monkeypatch.setattr(cloud_setup, "initialize", lambda url: calls.append(url) or (470, 2188, "10 MB"))
    cloud_setup.main()
    assert calls == ["direct-test-url"]
    assert "Ready: 470 restaurants, 2188 branch menus" in capsys.readouterr().out
