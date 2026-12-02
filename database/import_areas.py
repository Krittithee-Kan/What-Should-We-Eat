"""Back up and atomically import complete, audited discovery-area assignments."""
import argparse
import hashlib
import json
from pathlib import Path

from manage import backup, literal, sql

AREA_IDS = {'campus', 'canteens', 'entrances', 'tang_sin', 'market_station',
            'fourth_one', 'central_salaya', 'other'}


def validate(payload):
    rows = payload['assignments']
    if not payload['dataset_key'].startswith('areas-') or not rows:
        raise ValueError('A separate area dataset key and assignments are required.')
    if len({r['restaurant_id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate restaurant assignments.')
    for r in rows:
        if r['area_id'] not in AREA_IDS:
            raise ValueError('Unsupported area.')
        if not all(r.get(k) for k in ('method', 'source_url', 'reason')):
            raise ValueError('Location evidence and classification rationale are required.')


def import_areas(path):
    payload = json.loads(path.read_text())
    validate(payload)
    document = json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False)
    digest = hashlib.sha256(document.encode()).hexdigest()
    backup_path = backup()
    schema = (Path(__file__).parent / 'area_schema.sql').read_text()
    # Preserve every existing map column, including branch and brand menus.
    has_column = sql("SELECT count(*) FROM information_schema.columns WHERE "
                     "table_schema='public' AND table_name='map_catalog' "
                     "AND column_name='area_groups'").strip() == '1'
    view_sql = ''
    if not has_column:
        original = sql("SELECT pg_get_viewdef('public.map_catalog'::regclass,true)").strip().rstrip(';')
        view_sql = ("CREATE OR REPLACE VIEW public.map_catalog AS SELECT base.*, "
                    "(SELECT jsonb_build_array(x.area_id) FROM public.restaurant_area_assignments x "
                    "WHERE x.restaurant_id=base.id) AS area_groups FROM (" + original + ") base;")
    statement = "SET standard_conforming_strings=on; BEGIN; SELECT pg_advisory_xact_lock(774301);\n" + schema
    statement += "\nCREATE TEMP TABLE incoming_areas(payload jsonb) ON COMMIT DROP; INSERT INTO incoming_areas VALUES (" + literal(document) + "::jsonb);"
    statement += """
DO $$ BEGIN
 IF EXISTS(SELECT id FROM public.restaurants WHERE active EXCEPT
   SELECT x->>'restaurant_id' FROM incoming_areas,jsonb_array_elements(payload->'assignments') x)
 OR EXISTS(SELECT x->>'restaurant_id' FROM incoming_areas,jsonb_array_elements(payload->'assignments') x
   EXCEPT SELECT id FROM public.restaurants WHERE active) THEN
   RAISE EXCEPTION 'Assignments must cover exactly all active restaurants';
 END IF;
END $$;
INSERT INTO public.restaurant_area_assignments(restaurant_id,area_id,record)
 SELECT x->>'restaurant_id',x->>'area_id',x
 FROM incoming_areas,jsonb_array_elements(payload->'assignments') x
 ON CONFLICT(restaurant_id) DO UPDATE SET area_id=excluded.area_id,record=excluded.record
 WHERE restaurant_area_assignments.record IS DISTINCT FROM excluded.record;
"""
    statement += ("INSERT INTO audit.area_assignment_batches(snapshot_sha256,dataset_key,manifest) SELECT "
                  + literal(digest) + ",payload->>'dataset_key',payload FROM incoming_areas "
                  "ON CONFLICT(snapshot_sha256) DO NOTHING;" + view_sql + ' COMMIT;')
    sql(statement)
    receipt = dict(snapshot_sha256=digest, backup_before_import=str(backup_path),
                   assignments=len(payload['assignments']))
    path.with_suffix('.receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    import_areas(parser.parse_args().manifest)
