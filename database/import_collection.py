"""Import a reviewed collection additively, preserving other datasets and ZIP evidence.

Usage: python3 database/import_collection.py /absolute/path/to/manifest.json
The manifest is a factual collection, not a claim of current operation/prices.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

from manage import backup, distance, literal, sql

CUISINES = {'thai', 'japanese', 'chinese', 'korean', 'western', 'italian', 'other'}
DISH_TYPES = {'rice', 'noodles', 'soup', 'curry', 'sushi', 'shabu', 'bbq',
              'seafood', 'salad', 'fast food', 'snacks', 'bakery', 'dessert', 'drinks', 'other'}


def english(value):
    return isinstance(value, str) and bool(value.strip()) and not re.search('[\u0e00-\u0e7f]', value)


def validate(payload):
    if not re.fullmatch(r'collection-[a-z0-9-]+', payload['dataset_key']):
        raise ValueError('A separate collection dataset key is required.')
    for group in ['parents', 'restaurants', 'menus']:
        rows = payload[group]
        if len({r['id'] for r in rows}) != len(rows):
            raise ValueError('Duplicate IDs: ' + group)
    for p in payload['parents']:
        if not english(p['name']):
            raise ValueError('Parent needs an English name.')
    for r in payload['restaurants']:
        if not english(r['name']) or (r.get('branch_name') and not english(r['branch_name'])):
            raise ValueError('Restaurant needs English display fields: ' + r['id'])
        lat, lon = r['latitude'], r['longitude']
        if (type(lat) not in (int, float) or type(lon) not in (int, float)
                or not math.isfinite(lat) or not math.isfinite(lon)
                or not -90 <= lat <= 90 or not -180 <= lon <= 180 or distance(lat, lon) > 10):
            raise ValueError('Invalid or out-of-scope coordinates: ' + r['id'])
        if not r.get('location_accuracy') or not r.get('source_url') or not r.get('checked_at'):
            raise ValueError('Missing restaurant provenance: ' + r['id'])
    for m in payload['menus']:
        if not english(m['dish']) or (m.get('variant') and not english(m['variant'])):
            raise ValueError('Menu needs English display fields: ' + m['id'])
        if m['dish_type'] not in DISH_TYPES or m['cuisine'] not in CUISINES:
            raise ValueError('Unsupported menu classification: ' + m['id'])
        if m['price_scope'] != 'branch' or m['price_type'] not in {'exact', 'starting_at', 'range', 'unknown', 'promotion'}:
            raise ValueError('Unsupported branch menu scope/type: ' + m['id'])
        price = m['price_thb']
        if price is not None and (type(price) not in (int, float) or not math.isfinite(price)
                                   or price <= 0 or price != int(price)):
            raise ValueError('Listed prices must be positive whole baht: ' + m['id'])
        if m['price_status'] not in {'source_listed', 'unpriced'} or (m['price_status'] == 'unpriced' and price is not None):
            raise ValueError('Invalid price evidence status: ' + m['id'])
        if (price is None and m['price_type'] not in {'unknown', 'range'}
                or price is not None and m['price_type'] in {'unknown', 'range'}):
            raise ValueError('Price amount/type mismatch: ' + m['id'])
        if m['sales_channel'] not in {'unknown', 'delivery', 'dine_in', 'takeaway'}:
            raise ValueError('Invalid sales channel: ' + m['id'])
        if not m.get('source_url') or not m.get('checked_at') or not m.get('name_method'):
            raise ValueError('Missing menu provenance: ' + m['id'])
        if m.get('current_price_status') != 'unknown':
            raise ValueError('This collector does not establish current transaction prices.')
    mappings = payload.get('zip_mappings', [])
    if len({x['source_restaurant_id'] for x in mappings}) != len(mappings):
        raise ValueError('Duplicate ZIP mapping.')
    if any(not x.get('evidence_urls') or not x.get('notes') for x in mappings):
        raise ValueError('ZIP mapping requires identity evidence.')
    withdrawals = payload.get('withdrawn_menus', [])
    if len({x['id'] for x in withdrawals}) != len(withdrawals):
        raise ValueError('Duplicate withdrawal IDs.')
    if any(not x.get('reason') or not x.get('source_url') for x in withdrawals):
        raise ValueError('Withdrawal requires a reason and source.')
    if {x['id'] for x in withdrawals} & {m['id'] for m in payload['menus']}:
        raise ValueError('An observation cannot be submitted and withdrawn together.')
    for row in payload['restaurants'] + payload['menus']:
        inspected = datetime.fromisoformat(row['checked_at']).replace(tzinfo=timezone.utc) if len(row['checked_at']) == 10 else datetime.fromisoformat(row['checked_at'])
        if inspected.tzinfo is None or inspected > datetime.now(timezone.utc):
            raise ValueError('Inspection needs an actual, non-future timestamp: ' + row['id'])


def import_manifest(path):
    payload = json.loads(Path(path).read_text())
    validate(payload)
    document = json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False)
    digest = hashlib.sha256(document.encode()).hexdigest()
    backup_path = backup()
    # Conflicting IDs cannot silently overwrite an earlier collection or ZIP correction.
    statement = '''SET standard_conforming_strings=on;
BEGIN;
SELECT pg_advisory_xact_lock(774301);
CREATE TEMP TABLE collection_incoming(payload jsonb) ON COMMIT DROP;
INSERT INTO collection_incoming VALUES (''' + literal(document) + '''::jsonb);
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM collection_incoming i,jsonb_array_elements(i.payload->'restaurants') x
   JOIN public.restaurants r ON r.id=x->>'id'
   WHERE r.name<>x->>'name' OR r.latitude<>(x->>'latitude')::float8
      OR r.longitude<>(x->>'longitude')::float8) THEN
   RAISE EXCEPTION 'Restaurant identity/position conflicts with existing record';
 END IF;
 IF EXISTS(SELECT 1 FROM collection_incoming i,jsonb_array_elements(i.payload->'menus') x
   JOIN public.menu_items m ON m.id=x->>'id'
   WHERE m.restaurant_id<>x->>'restaurant_id' OR m.dish<>x->>'dish'
      OR m.variant IS DISTINCT FROM x->>'variant'
      OR m.price_thb IS DISTINCT FROM (x->>'price_thb')::numeric) THEN
   RAISE EXCEPTION 'Menu ID conflicts with existing observation';
 END IF;
 IF EXISTS(SELECT 1 FROM collection_incoming i,jsonb_array_elements(i.payload->'zip_mappings') x
   JOIN public.zip_restaurants z ON z.source_id=x->>'source_restaurant_id'
   WHERE z.canonical_restaurant_id IS NOT NULL
      AND z.canonical_restaurant_id<>x->>'canonical_restaurant_id') THEN
   RAISE EXCEPTION 'Existing ZIP mapping conflicts';
 END IF;
 IF EXISTS(SELECT 1 FROM collection_incoming i,jsonb_array_elements(i.payload->'withdrawn_menus') x
   LEFT JOIN public.menu_items m ON m.id=x->>'id'
   WHERE m.id IS NULL OR m.dataset_key<>i.payload->>'dataset_key') THEN
   RAISE EXCEPTION 'Withdrawal may only affect this collection namespace';
 END IF;
 IF EXISTS(SELECT 1 FROM collection_incoming i,jsonb_array_elements(i.payload->'zip_mappings') x
   LEFT JOIN public.zip_restaurants z ON z.source_id=x->>'source_restaurant_id'
   WHERE z.source_id IS NULL) THEN
   RAISE EXCEPTION 'ZIP mapping source identity does not exist';
 END IF;
END $$;
INSERT INTO public.parent_locations(id,name)
 SELECT x->>'id',x->>'name' FROM collection_incoming,jsonb_array_elements(payload->'parents') x
 ON CONFLICT(id) DO NOTHING;
INSERT INTO public.restaurants(id,name,branch_name,parent_location_id,latitude,longitude,location_accuracy,dataset_key)
 SELECT x->>'id',x->>'name',x->>'branch_name',x->>'parent_location_id',
 (x->>'latitude')::float8,(x->>'longitude')::float8,x->>'location_accuracy',payload->>'dataset_key'
 FROM collection_incoming,jsonb_array_elements(payload->'restaurants') x
 ON CONFLICT(id) DO NOTHING;
INSERT INTO audit.restaurant_evidence(restaurant_id,record)
 SELECT x->>'id',x FROM collection_incoming,jsonb_array_elements(payload->'restaurants') x
 ON CONFLICT(restaurant_id) DO NOTHING;
INSERT INTO public.menu_items(id,restaurant_id,dish,variant,dish_type,cuisine,price_thb,dataset_key)
 SELECT x->>'id',x->>'restaurant_id',x->>'dish',x->>'variant',x->>'dish_type',x->>'cuisine',
 (x->>'price_thb')::numeric,payload->>'dataset_key'
 FROM collection_incoming,jsonb_array_elements(payload->'menus') x
 ON CONFLICT(id) DO NOTHING;
INSERT INTO audit.menu_evidence(menu_item_id,record)
 SELECT x->>'id',x FROM collection_incoming,jsonb_array_elements(payload->'menus') x
 ON CONFLICT(menu_item_id) DO NOTHING;
INSERT INTO audit.sources(source_id,record)
 SELECT x->>'source_id',x FROM collection_incoming,jsonb_array_elements(payload->'sources') x
 ON CONFLICT(source_id) DO NOTHING;
UPDATE public.menu_items m SET active=false
 FROM collection_incoming,jsonb_array_elements(payload->'withdrawn_menus') x
 WHERE m.id=x->>'id';
UPDATE audit.menu_evidence e SET record=e.record || jsonb_build_object('collection_withdrawal',x)
 FROM collection_incoming,jsonb_array_elements(payload->'withdrawn_menus') x
 WHERE e.menu_item_id=x->>'id';
UPDATE public.zip_restaurants z SET canonical_restaurant_id=x->>'canonical_restaurant_id',
 name_en=x->>'name_en',mapping_record=x
 FROM collection_incoming,jsonb_array_elements(payload->'zip_mappings') x
 WHERE z.source_id=x->>'source_restaurant_id';
CREATE TABLE IF NOT EXISTS audit.collection_batches(
 snapshot_sha256 text PRIMARY KEY,dataset_key text NOT NULL,
 imported_at timestamptz NOT NULL DEFAULT now(),manifest jsonb NOT NULL);
INSERT INTO audit.collection_batches(snapshot_sha256,dataset_key,manifest)
 SELECT ''' + literal(digest) + ''',payload->>'dataset_key',payload FROM collection_incoming
 ON CONFLICT(snapshot_sha256) DO NOTHING;
INSERT INTO audit.import_runs(dataset_key,snapshot_sha256,restaurants,menu_items)
 SELECT payload->>'dataset_key',''' + literal(digest) + ''',jsonb_array_length(payload->'restaurants'),
 jsonb_array_length(payload->'menus') FROM collection_incoming
 WHERE NOT EXISTS(SELECT 1 FROM audit.import_runs WHERE snapshot_sha256=''' + literal(digest) + ''');
COMMIT;'''
    sql(statement)
    report = dict(dataset_key=payload['dataset_key'],snapshot_sha256=digest,
                  backup_before_import=str(backup_path), manifest=str(Path(path).resolve()),
                  submitted_restaurants=len(payload['restaurants']),submitted_menus=len(payload['menus']))
    Path(path).with_suffix('.receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    import_manifest(parser.parse_args().manifest)
