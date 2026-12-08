"""Sign up and log in rules. Storage is supplied by a user repository."""
import hashlib
import re
import threading
import time

from app.auth.passwords import DUMMY_HASH, hash_password, verify_password

USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,20}$")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


class AccountError(Exception):
    status = 400


class AuthenticationError(AccountError):
    status = 401


class UsernameTakenError(AccountError):
    status = 409


class TooManyAttemptsError(AccountError):
    status = 429


def normalize_username(value):
    if not isinstance(value, str):
        raise AccountError("Username is required.")
    username = value.strip().lower()
    if not USERNAME_PATTERN.fullmatch(username):
        raise AccountError("Username must be 3-20 characters: letters, numbers or _.")
    return username


def check_password(value):
    if not isinstance(value, str) or not value:
        raise AccountError("Password is required.")
    if len(value) < MIN_PASSWORD_LENGTH:
        raise AccountError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if len(value) > MAX_PASSWORD_LENGTH:
        raise AccountError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters.")
    return value


def public_user(user):
    return {"id": user["id"], "username": user["username"]}


class AccountService:
    def __init__(self, repository, clock=time.monotonic, max_attempts=5, lock_seconds=60, attempts=None):
        self.repository = repository
        self.clock = clock
        self.max_attempts = max_attempts
        self.lock_seconds = lock_seconds
        self._failures = {}
        self._lock = threading.Lock()
        self.attempts = attempts

    def sign_up(self, username, password):
        username = normalize_username(username)
        check_password(password)
        user = self.repository.create(username, hash_password(password))
        if user is None:
            raise UsernameTakenError("That username is already taken.")
        return public_user(user)

    def log_in(self, username, password, *, source=None):
        wrong = AuthenticationError("Wrong username or password.")
        try:
            username = normalize_username(username)
        except AccountError:
            raise wrong from None
        if not isinstance(password, str) or not 1 <= len(password) <= MAX_PASSWORD_LENGTH:
            raise wrong
        # HTTP callers supply a validated network source. Keep legacy in-process
        # callers compatible, but never use a global username bucket on HTTP.
        key = username if source is None else "login-v2:" + hashlib.sha256(
            (source + "\0" + username).encode()).hexdigest()
        self._check_not_locked(key)
        user = self.repository.find_by_username(username)
        stored = user["password_hash"] if user else DUMMY_HASH
        if not verify_password(password, stored) or user is None:
            self._record_failure(key)
            raise wrong
        with self._lock:
            self._failures.pop(key, None)
        if self.attempts:
            self.attempts.clear(key)
        return public_user(user)

    def _check_not_locked(self, username):
        if self.attempts:
            return self.attempts.check(username)
        with self._lock:
            count, locked_until = self._failures.get(username, (0, None))
            if locked_until is not None:
                if self.clock() < locked_until:
                    raise TooManyAttemptsError("Too many wrong attempts. Please wait a minute and try again.")
                self._failures.pop(username, None)

    def _record_failure(self, username):
        if self.attempts:
            return self.attempts.fail(username, self.max_attempts, self.lock_seconds)
        with self._lock:
            count, _ = self._failures.get(username, (0, None))
            count += 1
            locked_until = self.clock() + self.lock_seconds if count >= self.max_attempts else None
            self._failures[username] = (count, locked_until)
