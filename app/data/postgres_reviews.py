"""Store restaurant reviews in hosted PostgreSQL or the local Docker database.

All values travel as one hex-encoded JSON payload (only 0-9 and a-f reach SQL),
so quotes, backslashes or SQL inside a comment cannot change the query.
"""
import json
from app.data import cloud_postgres
import re

from app.data.postgres_users import run_with_docker

HEX = re.compile(r"^[0-9a-f]{2,20000}$")

PAYLOAD = "WITH p AS (SELECT convert_from(decode(:'payload', 'hex'), 'UTF8')::jsonb AS v)"

LIST_SQL = PAYLOAD + """
SELECT coalesce(json_agg(json_build_object(
  'user_id', r.user_id, 'username', u.username, 'rating', r.rating, 'comment', r.comment,
  'created_at', r.created_at, 'updated_at', r.updated_at) ORDER BY r.updated_at DESC), '[]'::json)
FROM public.restaurant_reviews r
JOIN public.app_users u ON u.id = r.user_id, p
WHERE r.restaurant_id = p.v->>'restaurant_id';
"""

UPSERT_SQL = PAYLOAD + """,
target AS (
  SELECT a.id FROM public.app_restaurants a, p WHERE a.id = p.v->>'restaurant_id'),
saved AS (
  INSERT INTO public.restaurant_reviews (restaurant_id, user_id, rating, comment)
  SELECT target.id, (p.v->>'user_id')::bigint, (p.v->>'rating')::smallint, p.v->>'comment'
  FROM target, p
  ON CONFLICT (restaurant_id, user_id) DO UPDATE
    SET rating = excluded.rating, comment = excluded.comment, updated_at = now()
  RETURNING restaurant_id)
SELECT json_build_object('saved', count(*) > 0) FROM saved;
"""

BY_USER_SQL = PAYLOAD + """
SELECT coalesce(json_agg(json_build_object(
  'restaurant_id', r.restaurant_id, 'restaurant_name', a.name, 'branch_name', a.branch_name,
  'available', a.id IS NOT NULL, 'rating', r.rating, 'comment', r.comment,
  'created_at', r.created_at, 'updated_at', r.updated_at) ORDER BY r.updated_at DESC), '[]'::json)
FROM public.restaurant_reviews r
LEFT JOIN public.app_restaurants a ON a.id = r.restaurant_id, p
WHERE r.user_id = (p.v->>'user_id')::bigint;
"""

DELETE_SQL = PAYLOAD + """,
removed AS (
  DELETE FROM public.restaurant_reviews r USING p
  WHERE r.restaurant_id = p.v->>'restaurant_id' AND r.user_id = (p.v->>'user_id')::bigint
  RETURNING r.id)
SELECT json_build_object('deleted', count(*) > 0) FROM removed;
"""


def build_script(sql, payload):
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8").hex()
    if not HEX.fullmatch(encoded):
        raise ValueError("Review is too large")
    return f"\\set payload '{encoded}'\n{sql}"


class PostgresReviewRepository:
    persistent = True

    def __init__(self, run=run_with_docker):
        self._run = run

    def _answer(self, sql, payload):
        script = build_script(sql, payload)
        if self._run is run_with_docker and cloud_postgres.configured():
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8").hex()
            output = json.dumps(cloud_postgres.query_template(sql, {"payload": encoded}))
        else:
            output = self._run(script)
        try:
            return json.loads(output.strip())
        except json.JSONDecodeError:
            raise OSError("Review database returned an unexpected answer.") from None

    def list_for(self, restaurant_id):
        rows = self._answer(LIST_SQL, {"restaurant_id": restaurant_id})
        if not isinstance(rows, list):
            raise OSError("Review database returned an unexpected answer.")
        return rows

    def list_by_user(self, user_id):
        rows = self._answer(BY_USER_SQL, {"user_id": user_id})
        if not isinstance(rows, list):
            raise OSError("Review database returned an unexpected answer.")
        return rows

    def upsert(self, restaurant_id, user_id, rating, comment):
        answer = self._answer(UPSERT_SQL, {"restaurant_id": restaurant_id, "user_id": user_id,
                                           "rating": rating, "comment": comment})
        return bool(answer.get("saved"))

    def delete(self, restaurant_id, user_id):
        answer = self._answer(DELETE_SQL, {"restaurant_id": restaurant_id, "user_id": user_id})
        return bool(answer.get("deleted"))
