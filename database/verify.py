"""Operational verification against this project's isolated database.

Synthetic constraint probes are rolled back; no test restaurant/menu is retained.
"""
import hashlib
import json
import secrets
import socket
import struct
from datetime import datetime, timezone
from manage import HERE, DEFAULT_RELEASE, backup, compose, config, counts, distance, import_release, prepare, redact, sql

checks = []


def check(name, condition, detail=None):
    checks.append(dict(check=name, passed=bool(condition), detail=detail))
    if not condition:
        raise AssertionError(name)


def signature():
    return sql("SELECT md5(coalesce(string_agg(to_jsonb(r)::text, E'\\n' ORDER BY r.id),'')) FROM public.app_restaurants r;").strip()


def main():
    expected = prepare(DEFAULT_RELEASE)
    before = counts()
    managed_menu_count = int(sql("SELECT count(*) FROM public.menu_items WHERE active AND dataset_key='salaya-real';").strip())
    check('accepted_release_counts', before['restaurants'] == len(expected['restaurants'])
          and managed_menu_count == len(expected['menus']) and before['parent_locations'] == len(expected['parents']), before)
    check('requested_filter_values', before['cuisines'] == 6 and before['dish_types'] == 15)
    rs = json.loads(sql("SELECT json_agg(row_to_json(r)) FROM (SELECT latitude,longitude,distance_from_university_km FROM public.app_restaurants) r;"))
    check('distance_matches_independent_haversine', all(abs(distance(r['latitude'], r['longitude'])
          - r['distance_from_university_km']) < 1e-8 and r['distance_from_university_km'] <= 10 for r in rs))
    baseline = signature()
    import_release(DEFAULT_RELEASE)
    check('idempotent_import', signature() == baseline and counts() == before)
    # Invalid inserts must fail for the intended constraint, not a different FK.
    sql("""BEGIN;
    DO $$ BEGIN
      BEGIN
        INSERT INTO public.restaurants(id,name,latitude,longitude,location_accuracy)
        VALUES ('__database_validation__','Validation fixture',0,0,'test');
        RAISE EXCEPTION 'Expected radius constraint';
      EXCEPTION WHEN check_violation THEN NULL; END;
      BEGIN
        INSERT INTO public.restaurants(id,name,latitude,longitude,location_accuracy)
        VALUES ('__database_validation__','Validation fixture','NaN',100.32,'test');
        RAISE EXCEPTION 'Expected coordinate constraint';
      EXCEPTION WHEN check_violation THEN NULL; END;
      BEGIN
        INSERT INTO public.menu_items(id,restaurant_id,dish,dish_type,cuisine,price_thb)
        SELECT '__database_validation__',min(id),'Validation fixture','invalid_type','thai',1 FROM public.restaurants;
        RAISE EXCEPTION 'Expected dish-type FK';
      EXCEPTION WHEN foreign_key_violation THEN NULL; END;
      BEGIN
        INSERT INTO public.menu_items(id,restaurant_id,dish,dish_type,cuisine,price_thb)
        SELECT '__database_validation__',min(id),'Validation fixture','rice','invalid_cuisine',1 FROM public.restaurants;
        RAISE EXCEPTION 'Expected cuisine FK';
      EXCEPTION WHEN foreign_key_violation THEN NULL; END;
      BEGIN
        INSERT INTO public.menu_items(id,restaurant_id,dish,dish_type,cuisine,price_thb)
        SELECT '__database_validation__',min(id),'Validation fixture','rice','thai',0 FROM public.restaurants;
        RAISE EXCEPTION 'Expected positive price constraint';
      EXCEPTION WHEN check_violation THEN NULL; END;
      BEGIN
        INSERT INTO public.menu_items(id,restaurant_id,dish,dish_type,cuisine,price_thb)
        SELECT '__database_validation__',min(id),'Validation fixture','rice','thai',1.5 FROM public.restaurants;
        RAISE EXCEPTION 'Expected fractional price rejection, not rounding';
      EXCEPTION WHEN check_violation THEN NULL; END;
      BEGIN
        INSERT INTO public.menu_items(id,restaurant_id,dish,dish_type,cuisine,price_thb)
        VALUES ('__database_validation__','__missing_restaurant__','Validation fixture','rice','thai',1);
        RAISE EXCEPTION 'Expected restaurant FK';
      EXCEPTION WHEN foreign_key_violation THEN NULL; END;
      BEGIN
        INSERT INTO public.restaurants(id,name,parent_location_id,latitude,longitude,location_accuracy)
        VALUES ('__database_validation__','Validation fixture','__missing_parent__',13.79437473,100.32180011,'test');
        RAISE EXCEPTION 'Expected parent FK';
      EXCEPTION WHEN foreign_key_violation THEN NULL; END;
      -- Unknown price is preserved as NULL by the schema, never substituted with 0.
      INSERT INTO public.menu_items(id,restaurant_id,dish,dish_type,cuisine,price_thb)
      SELECT '__database_validation__',min(id),'Validation fixture','rice','thai',NULL FROM public.restaurants;
      IF (SELECT price_thb IS NOT NULL FROM public.menu_items WHERE id='__database_validation__') THEN
        RAISE EXCEPTION 'Unknown price was coerced';
      END IF;
    END $$;
    ROLLBACK;""")
    check('radius_coordinate_fk_category_and_price_constraints', signature() == baseline and counts() == before)
    values = config()
    count = compose('exec', '-T', '-e', 'PGPASSWORD', 'db', 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
                    '-h', '127.0.0.1', '-U', 'wswe_app', '-d', 'what_should_we_eat', '-Atq',
                    input='SELECT count(*) FROM public.app_restaurants;',
                    extra_env={'PGPASSWORD': values['WSWE_APP_PASSWORD']})
    check('application_password_authentication', int(count.strip()) == before['restaurants'])
    sql("""BEGIN; SET LOCAL ROLE wswe_app;
    DO $$ BEGIN
      BEGIN
        INSERT INTO public.parent_locations VALUES ('__database_validation__','Validation fixture');
        RAISE EXCEPTION 'Application unexpectedly has write access';
      EXCEPTION WHEN insufficient_privilege THEN NULL; END;
      BEGIN
        PERFORM 1 FROM audit.sources LIMIT 1;
        RAISE EXCEPTION 'Application unexpectedly has audit access';
      EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    END $$; ROLLBACK;""")
    check('application_is_read_only_and_audit_is_private', True)
    with socket.create_connection(('127.0.0.1', int(values['DATABASE_PORT'])), timeout=5) as sock:
        sock.sendall(struct.pack('!II', 8, 80877103))
        check('host_port_postgresql_protocol', sock.recv(1) in [b'S', b'N'])
    compose('restart', 'db')
    compose('up', '-d', '--wait', '--wait-timeout', '90')
    check('restart_preserves_catalog', counts() == before and signature() == baseline)
    path = backup()
    verify_database = 'wswe_verify_' + secrets.token_hex(5)
    sql('CREATE DATABASE ' + verify_database + ';')
    try:
        compose('exec', '-T', 'db', 'pg_restore', '-U', 'wswe_owner',
                '-d', verify_database, '--exit-on-error', binary=True, input=path.read_bytes())
        check('backup_restores_in_isolated_database', counts(verify_database) == before)
        restored = sql("SELECT md5(coalesce(string_agg(to_jsonb(r)::text, E'\\n' ORDER BY r.id),'')) FROM public.app_restaurants r;", verify_database).strip()
        check('restored_catalog_matches', restored == baseline)
    finally:
        sql('DROP DATABASE ' + verify_database + ';')
    check('no_validation_fixtures_retained', sql("SELECT count(*) FROM public.restaurants WHERE id='__database_validation__';").strip() == '0'
          and sql("SELECT count(*) FROM public.menu_items WHERE id='__database_validation__';").strip() == '0')
    return dict(backup_file=str(path), backup_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == '__main__':
    result = {}
    failure = None
    try:
        result = main()
    except Exception as error:
        failure = redact(error)
    report = dict(checked_at=datetime.now(timezone.utc).isoformat(),
                  passed=failure is None and all(c['passed'] for c in checks),
                  error=failure, checks=checks, **result)
    (HERE / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report['passed'] else 1)
