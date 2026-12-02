import json

import pytest

from app.data.postgres_users import PostgresUserRepository, build_script


class FakeDatabase:
    def __init__(self, answer):
        self.answer = answer
        self.scripts = []

    def __call__(self, script):
        self.scripts.append(script)
        return self.answer


def test_values_reach_sql_only_through_psql_variables():
    script = build_script("SELECT :'username';", username="krit_1")
    assert script.splitlines()[0] == "\\set username 'krit_1'"
    assert "SELECT :'username';" in script


@pytest.mark.parametrize("value", ["x'; DROP TABLE app_users; --", "a b", "back\\slash", "", None, "a" * 301])
def test_unsafe_values_are_refused_before_any_sql_runs(value):
    with pytest.raises(ValueError):
        build_script("SELECT 1;", username=value)


def test_find_returns_the_user_or_none():
    user = {"id": 1, "username": "krit", "password_hash": "scrypt$x"}
    assert PostgresUserRepository(FakeDatabase(json.dumps([user]))).find_by_username("krit") == user
    assert PostgresUserRepository(FakeDatabase("[]")).find_by_username("krit") is None


def test_create_returns_none_when_the_username_already_exists():
    database = FakeDatabase("[]")
    assert PostgresUserRepository(database).create("krit", "scrypt$16384$8$1$abc$def") is None
    assert "ON CONFLICT (username) DO NOTHING" in database.scripts[0]


def test_unexpected_database_output_becomes_a_service_error():
    with pytest.raises(OSError):
        PostgresUserRepository(FakeDatabase("not json")).find_by_username("krit")
