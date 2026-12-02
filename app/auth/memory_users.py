"""Accounts kept only in memory, used when the PostgreSQL database is not set up."""
import threading


class MemoryUserRepository:
    persistent = False

    def __init__(self):
        self._users = {}
        self._next_id = 1
        self._lock = threading.Lock()

    def find_by_username(self, username):
        with self._lock:
            user = self._users.get(username)
            return dict(user) if user else None

    def create(self, username, password_hash):
        with self._lock:
            if username in self._users:
                return None
            user = {"id": self._next_id, "username": username, "password_hash": password_hash}
            self._users[username] = user
            self._next_id += 1
            return {"id": user["id"], "username": username}
