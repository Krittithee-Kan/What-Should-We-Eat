"""Reviews kept only in memory, used in demo mode without the PostgreSQL database."""
import threading
from datetime import datetime, timezone


class MemoryReviewRepository:
    persistent = False

    def __init__(self, restaurant_exists=lambda restaurant_id: True, usernames=None,
                 restaurant_name=lambda restaurant_id: None):
        self._restaurant_exists = restaurant_exists
        self._restaurant_name = restaurant_name
        self._usernames = usernames or {}
        self._reviews = {}
        self._lock = threading.Lock()

    def remember_username(self, user_id, username):
        self._usernames[user_id] = username

    def list_for(self, restaurant_id):
        with self._lock:
            return [dict(review, username=self._usernames.get(review["user_id"], "user"))
                    for (rid, _), review in self._reviews.items() if rid == restaurant_id]

    def list_by_user(self, user_id):
        with self._lock:
            mine = [(rid, dict(review)) for (rid, uid), review in self._reviews.items() if uid == user_id]
        rows = []
        for restaurant_id, review in mine:
            exists = self._restaurant_exists(restaurant_id)
            rows.append({"restaurant_id": restaurant_id, "restaurant_name": self._restaurant_name(restaurant_id),
                         "branch_name": None, "available": exists, "rating": review["rating"],
                         "comment": review["comment"], "created_at": review["created_at"],
                         "updated_at": review["updated_at"]})
        return sorted(rows, key=lambda row: row["updated_at"], reverse=True)

    def upsert(self, restaurant_id, user_id, rating, comment):
        if not self._restaurant_exists(restaurant_id):
            return False
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            key = (restaurant_id, user_id)
            created = self._reviews.get(key, {}).get("created_at", now)
            self._reviews[key] = {"user_id": user_id, "rating": rating, "comment": comment,
                                  "created_at": created, "updated_at": now}
        return True

    def delete(self, restaurant_id, user_id):
        with self._lock:
            return self._reviews.pop((restaurant_id, user_id), None) is not None
