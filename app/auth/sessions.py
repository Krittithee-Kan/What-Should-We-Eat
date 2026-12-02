"""Logged-in sessions kept in server memory. Restarting the server logs everyone out."""
import secrets
import threading
import time

COOKIE_NAME = "wswe_session"
SESSION_SECONDS = 7 * 24 * 60 * 60


class SessionStore:
    def __init__(self, lifetime_seconds=SESSION_SECONDS, clock=time.time):
        self.lifetime_seconds = lifetime_seconds
        self.clock = clock
        self._sessions = {}
        self._lock = threading.Lock()

    def create(self, user):
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[token] = (dict(user), self.clock() + self.lifetime_seconds)
        return token

    def get(self, token):
        if not token:
            return None
        with self._lock:
            entry = self._sessions.get(token)
            if entry is None:
                return None
            user, expires_at = entry
            if self.clock() >= expires_at:
                del self._sessions[token]
                return None
            return dict(user)

    def delete(self, token):
        with self._lock:
            self._sessions.pop(token, None)
