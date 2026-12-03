"""Revocable sessions shared by all hosted instances; store token hashes only."""
import hashlib
import secrets

from app.auth.sessions import SESSION_SECONDS
from app.data.cloud_postgres import query


def token_hash(token):
    if not isinstance(token, str) or not 20 <= len(token) <= 128:
        return None
    return hashlib.sha256(token.encode()).hexdigest()


class PostgresSessionStore:
    def __init__(self, lifetime_seconds=SESSION_SECONDS):
        self.lifetime_seconds = lifetime_seconds

    def create(self, user):
        token = secrets.token_urlsafe(32)
        query("""WITH expired AS (
                   DELETE FROM public.app_sessions WHERE expires_at <= now())
                 INSERT INTO public.app_sessions(token_hash, user_id, expires_at)
                 VALUES (%s, %s, now() + %s * interval '1 second')""",
              (token_hash(token), user["id"], self.lifetime_seconds))
        return token

    def get(self, token):
        digest = token_hash(token)
        if digest is None:
            return None
        return query("""SELECT jsonb_build_object('id', u.id, 'username', u.username)
                        FROM public.app_sessions s JOIN public.app_users u ON u.id=s.user_id
                        WHERE s.token_hash=%s AND s.expires_at > now()""", (digest,))

    def delete(self, token):
        digest = token_hash(token)
        if digest:
            query("DELETE FROM public.app_sessions WHERE token_hash=%s", (digest,))
