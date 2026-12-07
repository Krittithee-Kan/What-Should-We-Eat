"""Catalog management through hosted PostgreSQL or the local owner transport."""
import json
import os
import subprocess

from app.data import postgres_catalog, cloud_postgres
from app.constants import CUISINES, CATEGORIES
from app.map.areas import AREA_CHOICES
from app.presentation import CUISINE_LABELS, CATEGORY_LABELS
from app.logic.manage import validate

DATABASE = 'what_should_we_eat'


class ConflictError(ValueError):
    pass


class NotFoundError(ValueError):
    pass


def query(statement):
    if os.environ.get('MAP_DATA_PATH'):
        raise ValueError('Restaurant management requires database mode. Restart without MAP_DATA_PATH.')
    try:
        if cloud_postgres.configured():
            result = cloud_postgres.query(statement)
        else:
            values = dict(line.split('=', 1) for line in postgres_catalog.CONFIG.read_text().splitlines()
                          if line and not line.startswith('#'))
            password = values['POSTGRES_PASSWORD']
            if not password:
                raise ValueError()
            response = subprocess.run(
                ['docker', 'exec', '-i', '-e', 'PGPASSWORD', postgres_catalog.CONTAINER,
                 'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-h', '127.0.0.1',
                 '-U', 'wswe_owner', '-d', DATABASE, '-Atq'],
                input=statement, text=True, encoding='utf-8', capture_output=True, timeout=20, check=False,
                env={**os.environ, 'PGPASSWORD': password})
            if response.returncode:
                raise ValueError()
            result = json.loads(response.stdout)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        raise OSError('Restaurant management is unavailable. Check the database setup.') from None
    if isinstance(result, dict) and result.get('error'):
        error = result['error']
        if result.get('status') == 409:
            raise ConflictError(error)
        if result.get('status') == 404:
            raise NotFoundError(error)
        raise ValueError(error)
    return result


def json_sql(payload):
    # Only hexadecimal bytes are embedded in SQL. Quotes, backslashes, psql commands
    # and SQL syntax in user strings cannot escape the JSON parameter.
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode().hex()
    return f"convert_from(decode('{encoded}','hex'),'UTF8')::jsonb"


def bootstrap(search='', deleted=False):
    if not isinstance(search, str) or len(search) > 200 or '\x00' in search:
        raise ValueError('Search must be text up to 200 characters.')
    query("SELECT public.expire_restaurant_changes();")
    parameter = json_sql({'search': search.strip()})
    condition = "NOT r.active AND EXISTS (SELECT 1 FROM audit.restaurant_edits e WHERE e.restaurant_id=r.id AND e.action='delete')" if deleted else 'r.active'
    result = query(f"""WITH catalog AS (
      SELECT r.id,r.name,r.branch_name,
        (SELECT count(*) FROM public.menu_items m WHERE m.restaurant_id=r.id AND m.active) AS dish_count,
        EXISTS (SELECT 1 FROM public.restaurant_change_proposals p
                WHERE p.restaurant_id=r.id AND p.status='pending') AS has_pending_proposal,
        CASE WHEN NOT r.active THEN md5(audit.restaurant_snapshot(r.id)::text) END AS revision
      FROM public.restaurants r WHERE {condition}
    ), filtered AS (
      SELECT * FROM catalog
      WHERE strpos(lower(name || ' ' || coalesce(branch_name,'')),
        lower({parameter}->>'search')) > 0
    ) SELECT jsonb_build_object(
      'total_count', (SELECT count(*) FROM catalog),
      'match_count', (SELECT count(*) FROM filtered),
      'restaurants', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', id, 'name', name, 'branch_name', branch_name,
        'dish_count', dish_count, 'revision', revision,
        'has_pending_proposal', has_pending_proposal) ORDER BY lower(name), id)
        FROM filtered),'[]'::jsonb),
      'parents', coalesce((SELECT jsonb_agg(jsonb_build_object('value',id,'label',name)
        ORDER BY name) FROM public.parent_locations),'[]'::jsonb));""")
    result.update(cuisines=[{'value':v, 'label':CUISINE_LABELS[v]} for v in CUISINES],
                  categories=[{'value':v, 'label':CATEGORY_LABELS[v]} for v in CATEGORIES],
                  areas=[{'value':v, 'label':label} for v,label in AREA_CHOICES])
    return result


def detail(restaurant_id):
    if not isinstance(restaurant_id, str) or not restaurant_id or len(restaurant_id) > 500:
        raise ValueError('A restaurant ID is required.')
    return query(f"SELECT audit.manage_restaurant('detail', {json_sql({'id':restaurant_id})});")


def mutate(action, payload):
    if action not in {'add', 'update', 'delete', 'restore'}:
        raise ValueError('Unknown restaurant action.')
    data = validate(payload, action)
    result = query(f"SELECT audit.manage_restaurant('{action}', {json_sql(data)});")
    from app.map.service import invalidate_catalog
    invalidate_catalog()
    return result
