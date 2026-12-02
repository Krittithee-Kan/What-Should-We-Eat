"""Read the local Docker PostgreSQL catalog without an extra Python dependency.

Only a fixed read-only query is executed. No user input is interpolated into SQL.
Credentials travel in the subprocess environment, never command-line arguments.
"""
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / '.env.database'
CONTAINER = 'what-should-we-eat-db-db-1'
DATABASE = 'what_should_we_eat'
QUERY = "SELECT coalesce(jsonb_agg(to_jsonb(r) ORDER BY r.id),'[]'::jsonb) FROM public.map_catalog r;"


def configured():
    return CONFIG.is_file()


def load_rows():
    try:
        values = dict(line.split('=', 1) for line in CONFIG.read_text().splitlines()
                      if line and not line.startswith('#'))
        password = values['WSWE_APP_PASSWORD']
        if not password:
            raise ValueError('Missing database credential')
        result = subprocess.run(
            ['docker', 'exec', '-i', '-e', 'PGPASSWORD', CONTAINER,
             'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-h', '127.0.0.1',
             '-U', 'wswe_app', '-d', DATABASE, '-Atq'],
            input=QUERY, text=True, encoding='utf-8', capture_output=True, timeout=10,
            env={**os.environ, 'PGPASSWORD': password}, check=False)
        if result.returncode:
            raise ValueError('Database query failed')
        rows = json.loads(result.stdout)
        if not isinstance(rows, list):
            raise ValueError('Database did not return a catalog')
        for row in rows:
            row['area_name'] = row.get('parent_location')
            row['is_demo'] = False
            row['business_status'] = 'unknown'
            row['menu_items'] = [dict(item, category=item['dish_type'])
                                 for item in row.get('menu', [])]
        return rows
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        # Do not expose credentials, SQL, Docker internals or process stderr via HTTP.
        raise OSError('Restaurant database is unavailable.') from None
