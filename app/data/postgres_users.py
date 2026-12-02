"""Store accounts in hosted PostgreSQL or the local Docker database.

Values reach SQL only through psql variables (:'name'), which psql quotes safely,
and every value is checked against a strict character set first.
Credentials travel in the subprocess environment, never command-line arguments.
"""
import json
import os
import re
import subprocess

from app.data import cloud_postgres
from app.data.postgres_catalog import CONFIG, CONTAINER

SAFE_VALUE = re.compile(r"^[A-Za-z0-9_$=\-]{1,300}$")

FIND_SQL = """
SELECT coalesce(json_agg(json_build_object(
  'id', id, 'username', username, 'password_hash', password_hash)), '[]'::json)
FROM public.app_users WHERE username = :'username';
"""

CREATE_SQL = """
WITH created AS (
  INSERT INTO public.app_users (username, password_hash)
  VALUES (:'username', :'password_hash')
  ON CONFLICT (username) DO NOTHING
  RETURNING id, username)
SELECT coalesce(json_agg(json_build_object('id', id, 'username', username)), '[]'::json)
FROM created;
"""


def _set_lines(values):
    lines = []
    for name, value in values.items():
        if not isinstance(value, str) or not SAFE_VALUE.fullmatch(value):
            raise ValueError(f"Unsafe value for {name}")
        lines.append(f"\\set {name} '{value}'")
    return "\n".join(lines)


def build_script(sql, **values):
    return _set_lines(values) + "\n" + sql


def _app_password():
    values = dict(line.split("=", 1) for line in CONFIG.read_text().splitlines()
                  if line and not line.startswith("#"))
    password = values.get("WSWE_APP_PASSWORD")
    if not password:
        raise ValueError("Missing database credential")
    return password


def run_with_docker(script):
    try:
        password = _app_password()
        result = subprocess.run(
            ["docker", "exec", "-i", "-e", "PGPASSWORD", CONTAINER,
             "psql", "-X", "-v", "ON_ERROR_STOP=1", "-h", "127.0.0.1",
             "-U", "wswe_app", "-d", "what_should_we_eat", "-Atq"],
            input=script, text=True, encoding="utf-8", capture_output=True, timeout=10,
            env={**os.environ, "PGPASSWORD": password}, check=False)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        raise OSError("Account database is unavailable.") from None
    if result.returncode:
        raise OSError("Account database is unavailable.")
    return result.stdout


class PostgresUserRepository:
    persistent = True

    def __init__(self, run=run_with_docker):
        self._run = run

    def _rows(self, sql, **values):
        script = build_script(sql, **values)
        if self._run is run_with_docker and cloud_postgres.configured():
            output = json.dumps(cloud_postgres.query_template(sql, values))
        else:
            output = self._run(script)
        try:
            rows = json.loads(output.strip() or "[]")
        except json.JSONDecodeError:
            raise OSError("Account database returned an unexpected answer.") from None
        if not isinstance(rows, list):
            raise OSError("Account database returned an unexpected answer.")
        return rows

    def find_by_username(self, username):
        rows = self._rows(FIND_SQL, username=username)
        return rows[0] if rows else None

    def create(self, username, password_hash):
        rows = self._rows(CREATE_SQL, username=username, password_hash=password_hash)
        return rows[0] if rows else None
