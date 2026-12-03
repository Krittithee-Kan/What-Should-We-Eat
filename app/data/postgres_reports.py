"""Store menu reports in hosted PostgreSQL or the local Docker database.

The web app may only read reports and call public.menu_report_action.
That database function counts the confirmations and changes the menu
when enough people agree, so the app itself never edits menu_items.
"""
import json
from app.data import cloud_postgres

from app.data.postgres_reviews import PAYLOAD, build_script
from app.data.postgres_users import run_with_docker

LIST_SQL = PAYLOAD + """
SELECT coalesce(json_agg(json_build_object(
  'id', r.id, 'kind', r.kind, 'menu_item_id', r.menu_item_id, 'dish', r.dish, 'variant', r.variant,
  'dish_type', r.dish_type, 'cuisine', r.cuisine, 'old_price', r.old_price, 'new_price', r.new_price,
  'created_at', r.created_at,
  'voters', (SELECT coalesce(json_agg(v.user_id ORDER BY v.created_at), '[]'::json)
             FROM public.menu_report_votes v WHERE v.report_id = r.id))
  ORDER BY r.created_at), '[]'::json)
FROM public.menu_reports r, p
WHERE r.restaurant_id = p.v->>'restaurant_id' AND r.status = 'pending';
"""

ACTION_SQL = PAYLOAD + """
SELECT public.menu_report_action(p.v->>'action', p.v - 'action') FROM p;
"""


class PostgresReportRepository:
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
            raise OSError("Report database returned an unexpected answer.") from None

    def list_for(self, restaurant_id):
        rows = self._answer(LIST_SQL, {"restaurant_id": restaurant_id})
        if not isinstance(rows, list):
            raise OSError("Report database returned an unexpected answer.")
        return rows

    def act(self, action, payload):
        return self._answer(ACTION_SQL, dict(payload, action=action))
