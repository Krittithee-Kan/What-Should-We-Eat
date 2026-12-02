import pytest

from app.auth.accounts import (
    AccountError,
    AccountService,
    AuthenticationError,
    TooManyAttemptsError,
    UsernameTakenError,
    check_password,
    normalize_username,
)
from app.auth.memory_users import MemoryUserRepository
from app.auth.passwords import hash_password, verify_password
from app.auth.sessions import SessionStore


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make_service(clock=None):
    return AccountService(MemoryUserRepository(), clock=clock or FakeClock())


def test_password_hash_is_salted_and_never_contains_the_password():
    first = hash_password("password123")
    second = hash_password("password123")
    assert first != second
    assert "password123" not in first
    assert first.startswith("scrypt$")


def test_verify_password_accepts_only_the_right_password():
    stored = hash_password("password123")
    assert verify_password("password123", stored)
    assert not verify_password("password124", stored)


@pytest.mark.parametrize("stored", ["", "plain-text", "md5$abc", "scrypt$1$2$3", None])
def test_verify_password_rejects_malformed_hashes(stored):
    assert not verify_password("password123", stored)


def test_username_is_trimmed_and_lowercased():
    assert normalize_username("  Krit_1 ") == "krit_1"


@pytest.mark.parametrize("username", ["ab", "a" * 21, "has space", "dash-name", "thai_ชื่อ", "", None, 123])
def test_invalid_usernames_are_rejected(username):
    with pytest.raises(AccountError):
        normalize_username(username)


@pytest.mark.parametrize("password", ["", "short", "x" * 129, None])
def test_invalid_passwords_are_rejected(password):
    with pytest.raises(AccountError):
        check_password(password)


def test_password_length_limits_are_inclusive():
    assert check_password("x" * 8)
    assert check_password("x" * 128)


def test_sign_up_then_log_in():
    service = make_service()
    created = service.sign_up("Krit_1", "password123")
    assert created == {"id": 1, "username": "krit_1"}
    assert service.log_in("KRIT_1", "password123") == created


def test_sign_up_never_returns_the_password_hash():
    service = make_service()
    assert "password_hash" not in service.sign_up("krit", "password123")
    assert "password_hash" not in service.log_in("krit", "password123")


def test_duplicate_username_is_rejected_regardless_of_case():
    service = make_service()
    service.sign_up("krit", "password123")
    with pytest.raises(UsernameTakenError):
        service.sign_up("KRIT", "different456")


def test_wrong_password_and_unknown_user_give_the_same_message():
    service = make_service()
    service.sign_up("krit", "password123")
    with pytest.raises(AuthenticationError) as wrong_password:
        service.log_in("krit", "wrongpass1")
    with pytest.raises(AuthenticationError) as unknown_user:
        service.log_in("nobody", "password123")
    assert str(wrong_password.value) == str(unknown_user.value)


def test_invalid_username_at_log_in_is_a_normal_wrong_login():
    with pytest.raises(AuthenticationError):
        make_service().log_in("x", "password123")


def test_five_wrong_attempts_lock_the_account_for_a_minute():
    clock = FakeClock()
    service = make_service(clock)
    service.sign_up("krit", "password123")
    for _ in range(5):
        with pytest.raises(AuthenticationError):
            service.log_in("krit", "wrongpass1")
    with pytest.raises(TooManyAttemptsError):
        service.log_in("krit", "password123")
    clock.now += 61
    assert service.log_in("krit", "password123")["username"] == "krit"


def test_successful_log_in_resets_the_failure_count():
    service = make_service()
    service.sign_up("krit", "password123")
    for _ in range(4):
        with pytest.raises(AuthenticationError):
            service.log_in("krit", "wrongpass1")
    service.log_in("krit", "password123")
    for _ in range(4):
        with pytest.raises(AuthenticationError):
            service.log_in("krit", "wrongpass1")
    assert service.log_in("krit", "password123")["username"] == "krit"


def test_session_create_get_and_delete():
    sessions = SessionStore(clock=FakeClock())
    token = sessions.create({"id": 1, "username": "krit"})
    assert sessions.get(token) == {"id": 1, "username": "krit"}
    sessions.delete(token)
    assert sessions.get(token) is None


def test_session_tokens_are_unique_and_unknown_tokens_fail():
    sessions = SessionStore(clock=FakeClock())
    tokens = {sessions.create({"id": 1, "username": "krit"}) for _ in range(50)}
    assert len(tokens) == 50
    assert sessions.get("made-up-token") is None
    assert sessions.get(None) is None


def test_session_expires():
    clock = FakeClock()
    sessions = SessionStore(lifetime_seconds=60, clock=clock)
    token = sessions.create({"id": 1, "username": "krit"})
    clock.now += 59
    assert sessions.get(token) is not None
    clock.now += 1
    assert sessions.get(token) is None
