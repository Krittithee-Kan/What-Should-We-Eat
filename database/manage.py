"""Manage the local Docker database using Python's standard library and psql.

Never reads sample/demo data or writes application code or saved/restaurants.json.
"""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ENV = ROOT / '.env.database'
DEFAULT_RELEASE = ROOT.parent / 'restaurant-dataset' / 'next-release'


def config(create=False):
    if not ENV.exists():
        if not create:
            raise ValueError('Run python3 database/manage.py start first.')
        owner, app = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        content = ('DATABASE_PORT=5433\nPOSTGRES_PASSWORD=' + owner
                   + '\nWSWE_APP_PASSWORD=' + app
                   + '\nDATABASE_URL=postgresql://wswe_app:' + app
                   + '@127.0.0.1:5433/what_should_we_eat\n')
        fd = os.open(ENV, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(content)
    values = dict(line.split('=', 1) for line in ENV.read_text().splitlines()
                  if line and not line.startswith('#'))
    if not all(values.get(k) for k in ['POSTGRES_PASSWORD', 'WSWE_APP_PASSWORD']):
        raise ValueError('The local database configuration is missing credentials.')
    port = int(values.get('DATABASE_PORT', '5433'))
    if not 1 <= port <= 65535:
        raise ValueError('DATABASE_PORT is invalid.')
    return values


def redact(value):
    text = str(value)
    if ENV.exists():
        for k, v in config().items():
            if 'PASSWORD' in k or k == 'DATABASE_URL':
                text = text.replace(v, '[redacted]')
    return text


def compose(*args, input=None, binary=False, extra_env=None):
    config()
    command = ['docker', 'compose', '--env-file', str(ENV), '-f',
               str(ROOT / 'compose.database.yaml'), *args]
    result = subprocess.run(command, input=input, capture_output=True,
                            text=not binary, encoding=None if binary else 'utf-8', cwd=ROOT,
                            env={**os.environ, **(extra_env or {})})
    if result.returncode:
        error = result.stderr.decode(errors='replace') if binary else result.stderr
        raise RuntimeError(redact(error))
    return result.stdout


def sql(statement, database='what_should_we_eat'):
    return compose('exec', '-T', 'db', 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
                   '-U', 'wswe_owner', '-d', database, '-Atq', input=statement)


def literal(value):
    # Every SQL call using this sets standard_conforming_strings to on.
    return "'" + value.replace("'", "''") + "'"


def start():
    values = config(create=True)
    compose('config', '--quiet')
    compose('up', '-d', '--wait', '--wait-timeout', '90')
    sql((HERE / 'schema.sql').read_text())
    if (HERE / 'bulk_schema.sql').exists():
        sql((HERE / 'bulk_schema.sql').read_text())
    sql((HERE / 'management.sql').read_text())
    if (HERE / 'auth_schema.sql').exists():
        sql((HERE / 'auth_schema.sql').read_text())
    if (HERE / 'review_schema.sql').exists():
        sql((HERE / 'review_schema.sql').read_text())
    if (HERE / 'report_schema.sql').exists():
        sql((HERE / 'report_schema.sql').read_text())
    if (HERE / 'change_schema.sql').exists():
        sql((HERE / 'change_schema.sql').read_text())
    sql('SET standard_conforming_strings=on; ALTER ROLE wswe_app PASSWORD '
        + literal(values['WSWE_APP_PASSWORD']) + ';')
    print('Database is healthy. Credentials: ' + str(ENV))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'),
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def distance(lat, lon):
    a, b, c, d = map(math.radians, [13.79437473, 100.32180011, lat, lon])
    return 12742.0176 * math.asin(min(1.0, math.sqrt(
        math.sin((c-a)/2)**2 + math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2)))


def prepare(release):
    release = Path(release).resolve()
    validation = read_json(release / 'reports/validation_report.json')
    if not validation.get('validation_passed'):
        raise ValueError('The release has not passed validation.')
    inventory = {r['path']: r for r in read_json(release / 'evidence/output_inventory.json')['files']}
    names = ['data/restaurants.json', 'data/menu_items.json', 'data/locations.csv', 'data/sources.csv']
    for name in names:
        actual = hashlib.sha256((release / name).read_bytes()).hexdigest()
        if name not in inventory or actual != inventory[name]['sha256']:
            raise ValueError('Release inventory mismatch: ' + name)
    restaurants = read_json(release / 'data/restaurants.json')
    menus = read_json(release / 'data/menu_items.json')
    def rows(name):
        with (release / 'data' / name).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    locations = {r['location_id']: r for r in rows('locations.csv')}
    sources = {r['source_id']: r for r in rows('sources.csv')}
    ready, parent_ids, source_ids = [], set(), set()
    if not restaurants:
        raise ValueError('Refusing to deactivate a catalog from an empty restaurant release.')
    if len({r['restaurant_id'] for r in restaurants}) != len(restaurants):
        raise ValueError('Duplicate restaurant IDs.')
    for r in restaurants:
        lat, lon = r['latitude'], r['longitude']
        name = r.get('name_en') or r['display_name']
        if r['release_set'] != 'map' or not r['source_ids'] or not name or re.search('[\u0e00-\u0e7f]', name):
            raise ValueError('Restaurant is not accepted English map data: ' + r['restaurant_id'])
        if (type(lat) not in [int, float] or type(lon) not in [int, float]
                or not math.isfinite(lat) or not math.isfinite(lon)
                or not -90 <= lat <= 90 or not -180 <= lon <= 180 or distance(lat, lon) > 10):
            raise ValueError('Invalid/out-of-scope position: ' + r['restaurant_id'])
        if abs(distance(lat, lon) - r['distance_from_university_km']) > 1e-8:
            raise ValueError('Release distance mismatch.')
        parent = r.get('parent_location_id')
        if parent:
            if parent not in locations:
                raise ValueError('Unresolved parent location: ' + parent)
            parent_ids.add(parent)
        source_ids.update(r['source_ids'])
        ready.append(dict(id=r['restaurant_id'], name=name, branch_name=r.get('branch_name'),
                          parent_location_id=parent, latitude=lat, longitude=lon,
                          location_accuracy=r['location_accuracy']))
    parents = []
    for pid in sorted(parent_ids):
        r = locations[pid]
        name = r['name_en']
        # Both labels occur verbatim in accepted provider branch fields.
        for candidate in ['Central Salaya', 'Lotus Salaya']:
            if any(x.get('parent_location_id') == pid and x.get('branch_name') == candidate for x in restaurants):
                name = candidate
        if not name:
            raise ValueError('Parent has no source-backed English name: ' + pid)
        parents.append(dict(id=pid, name=name))
        source_ids.update(json.loads(r['source_ids']))
    restaurant_ids = {r['id'] for r in ready}
    dish_types = {'rice','noodles','soup','curry','sushi','shabu','bbq','seafood','salad','fast food','snacks','bakery','dessert','drinks','other'}
    cuisines = {'thai','japanese','chinese','korean','western','italian','other'}
    clean_menus = []
    for m in menus:
        price = m.get('price_thb')
        valid_price = type(price) in [int, float] and math.isfinite(price) and price > 0 and int(price) == price
        if (m.get('release_set') != 'ready' or m.get('price_scope') != 'branch'
                or m.get('price_type') != 'exact' or not valid_price
                or m['restaurant_id'] not in restaurant_ids or not m.get('checked_at')
                or not m.get('source_url') or m.get('source_id') not in sources
                or m.get('category') not in dish_types or m.get('cuisine') not in cuisines):
            raise ValueError('Menu is not an accepted exact-price branch item: ' + m['menu_item_id'])
        dish = m.get('name_en') or m.get('display_name')
        if not dish or re.search('[\u0e00-\u0e7f]', dish):
            raise ValueError('Menu has no English source spelling.')
        source_ids.add(m['source_id'])
        clean_menus.append(dict(id=m['menu_item_id'], restaurant_id=m['restaurant_id'],
                               dish=dish, variant=m.get('variant'), dish_type=m['category'],
                               cuisine=m['cuisine'], price_thb=int(price)))
    if len({m['id'] for m in clean_menus}) != len(clean_menus):
        raise ValueError('Duplicate menu IDs.')
    if not source_ids.issubset(sources):
        raise ValueError('Missing evidence source IDs.')
    payload = dict(parents=parents, restaurants=ready, menus=clean_menus,
                   restaurant_evidence=restaurants, menu_evidence=menus,
                   sources=[sources[s] for s in sorted(source_ids)])
    payload['snapshot_sha256'] = hashlib.sha256(json.dumps(payload, ensure_ascii=False,
        sort_keys=True, allow_nan=False).encode()).hexdigest()
    return payload


def import_release(release):
    payload = prepare(release)
    document = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    statement = ('SET standard_conforming_strings=on; BEGIN;\n'
                 "SELECT pg_advisory_xact_lock(774301);\n"
                 'CREATE TEMP TABLE incoming(payload jsonb) ON COMMIT DROP;\n'
                 'INSERT INTO incoming VALUES (' + literal(document) + '::jsonb);\n'
                 + (HERE / 'import.sql').read_text() + '\nCOMMIT;')
    sql(statement)
    print(json.dumps(dict(imported_restaurants=len(payload['restaurants']),
                         imported_parent_locations=len(payload['parents']),
                         imported_branch_menu_items=len(payload['menus']),
                         snapshot_sha256=payload['snapshot_sha256']), indent=2))


def counts(database='what_should_we_eat'):
    return json.loads(sql("SELECT json_build_object('restaurants',"
        "(SELECT count(*) FROM public.app_restaurants),'parent_locations',"
        "(SELECT count(*) FROM public.parent_locations),'menu_items',"
        "(SELECT count(*) FROM public.menu_items WHERE active),'cuisines',"
        "(SELECT count(*) FROM public.cuisines),'dish_types',"
        "(SELECT count(*) FROM public.dish_types),'server_version',current_setting('server_version'));", database))


def backup():
    folder = HERE / 'backups'
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / ('what_should_we_eat_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '.dump')
    body = compose('exec', '-T', 'db', 'pg_dump', '-U', 'wswe_owner',
                   '-d', 'what_should_we_eat', '--format=custom', binary=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(body)
    return path


def export_catalog():
    body = sql("SELECT coalesce(jsonb_agg(to_jsonb(r) ORDER BY r.id),'[]'::jsonb) FROM public.app_restaurants r;")
    path = HERE / 'catalog.json'
    path.write_text(json.dumps(json.loads(body), ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['start','import','status','backup','export','stop'])
    parser.add_argument('--release', type=Path, default=DEFAULT_RELEASE)
    args = parser.parse_args()
    if args.command == 'start':
        start()
    elif args.command == 'import':
        import_release(args.release)
    elif args.command == 'status':
        print(json.dumps(counts(), indent=2))
    elif args.command == 'backup':
        print(backup())
    elif args.command == 'export':
        print(export_catalog())
    elif args.command == 'stop':
        compose('stop')
        print('Stopped; persistent data retained.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError) as error:
        print(redact(error), file=sys.stderr)
        sys.exit(1)
