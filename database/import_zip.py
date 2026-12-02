"""Preserve the real ZIP and import explicitly reviewed menu pairs.

Original rows stay private. A source-listed price is not a current-price claim.
No geocoding, automatic identity merge, brand-to-branch assignment or translation.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from manage import DEFAULT_RELEASE, HERE, backup, literal, sql

REVIEW = DEFAULT_RELEASE / 'zip-import/menu_review.json'
DATASET = 'zip-v1.11-real'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(review_path=REVIEW):
    review = json.loads(Path(review_path).read_text())
    path = Path(review['zip_file'])
    raw = path.read_bytes()
    if digest(raw) != review['zip_sha256']:
        raise ValueError('ZIP checksum differs from reviewed source.')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def read(name):
            return z.read('app_v1_real/' + name).decode('utf-8-sig')
        def rows(name):
            return list(csv.DictReader(io.StringIO(read(name))))
        manifest = json.loads(read('manifest.json'))
        restaurants, menus = rows('restaurants.csv'), rows('menu_items.csv')
        rights, verification = rows('source_rights.csv'), rows('verification_audit.csv')
        read('README.md')
    if manifest.get('data_version') != '1.11.0-real':
        raise ValueError('Only the reviewed real ZIP is supported.')
    if len(restaurants) != 200 or len(menus) != 880:
        raise ValueError('Unexpected ZIP record counts.')
    if any(m['price_status'] not in {'source_listed', 'unpriced'} for m in menus):
        raise ValueError('Unexpected price status; demo/estimated prices are forbidden.')
    identities = {m['source_restaurant_id']: m for m in review['identity_mapping']}
    menu_rows, evidence, sources = [], [], {}
    for reviewed in review['menus']:
        original = menus[reviewed['zip_menu_row'] - 1]
        identity = identities[original['restaurant_id']]
        if (original['restaurant_id'] != reviewed['source_restaurant_id']
                or original['item_name'] != reviewed['original_item_name']
                or identity['canonical_restaurant_id'] != reviewed['canonical_restaurant_id']
                or not identity['evidence_urls']):
            raise ValueError('Unresolved source row or restaurant identity.')
        if original['price_status'] != 'source_listed' or original['currency'] != 'THB':
            raise ValueError('A listed THB source price is required.')
        if original['price_source_url'] != reviewed['source_image_url']:
            raise ValueError('Evidence image differs from ZIP source.')
        for file_key, hash_key in [('evidence_file', 'evidence_sha256'),
                                   ('page_evidence_file', 'page_evidence_sha256')]:
            if digest((DEFAULT_RELEASE / reviewed[file_key]).read_bytes()) != reviewed[hash_key]:
                raise ValueError('Reviewed evidence changed.')
        asset = reviewed['source_image_url'].rsplit('/', 1)[-1]
        if asset not in (DEFAULT_RELEASE / reviewed['page_evidence_file']).read_text():
            raise ValueError('Image is not linked by the reviewed merchant page.')
        price = reviewed['price_thb']
        if type(price) is not int or price <= 0:
            raise ValueError('Reviewed price must be exact positive whole baht.')
        if not reviewed['dish'] or re.search('[\u0e00-\u0e7f]', reviewed['dish']):
            raise ValueError('English source spelling is required.')
        if reviewed['price_status'] != 'source_listed' or reviewed['current_price_status'] != 'unknown':
            raise ValueError('Do not upgrade historical prices to current verification.')
        identity_key = json.dumps([original['restaurant_id'], original['item_name'],
                                   original['source_url'], reviewed['variant']], ensure_ascii=False)
        mid = 'zip-menu-' + digest(identity_key.encode())[:20]
        sid = 'zip-source-' + digest(reviewed['source_image_url'].encode())[:20]
        menu_rows.append(dict(id=mid, restaurant_id=reviewed['canonical_restaurant_id'],
                             dish=reviewed['dish'], variant=reviewed['variant'],
                             dish_type=reviewed['dish_type'], cuisine=reviewed['cuisine'], price_thb=price))
        evidence.append(dict(reviewed, menu_item_id=mid, restaurant_id=reviewed['canonical_restaurant_id'],
                             source_id=sid, price_scope='branch', price_type='exact',
                             original_zip_row=original, zip_sha256=review['zip_sha256'],
                             original_price_thb=original['price'],
                             price_correction=original['price'] != str(price),
                             reuse_status='private_user_supplied_archive_no_open_license_claim'))
        sources[sid] = dict(source_id=sid, source_url=reviewed['source_url'],
                            source_image_url=reviewed['source_image_url'], checked_at=reviewed['checked_at'],
                            evidence_sha256=reviewed['evidence_sha256'],
                            reuse_status='private_factual_transcription_no_image_redistribution')
    if not menu_rows or len({m['id'] for m in menu_rows}) != len(menu_rows):
        raise ValueError('Empty or duplicate reviewed menus.')
    return dict(snapshot_sha256=review['zip_sha256'], filename=path.name,
                manifest=manifest, source_rights=rights, verification_audit=verification,
                restaurants=restaurants, original_menus=menus, menus=menu_rows,
                menu_evidence=evidence, sources=list(sources.values()),
                identity_mapping=review['identity_mapping'])


def import_zip():
    payload = prepare()
    # Existing map identities must agree, not merely share an ID string.
    actual = {r['id']: r for r in json.loads(sql(
        'SELECT json_agg(row_to_json(r)) FROM public.app_restaurants r;'))}
    for match in payload['identity_mapping']:
        row = actual.get(match['canonical_restaurant_id'])
        if not row or row['name'] != match['display_name'] or row['distance_from_university_km'] > 10:
            raise ValueError('Mapped restaurant is missing or outside the accepted map catalog.')
    backup_file = backup()
    sql('SET standard_conforming_strings=on; BEGIN;\n'
        'SELECT pg_advisory_xact_lock(774301);\n'
        'CREATE TEMP TABLE zip_incoming(payload jsonb) ON COMMIT DROP;\n'
        'INSERT INTO zip_incoming VALUES (' + literal(json.dumps(payload, ensure_ascii=False, allow_nan=False))
        + '::jsonb);\n' + (HERE / 'import_zip.sql').read_text() + '\nCOMMIT;')
    report = dict(zip_sha256=payload['snapshot_sha256'], archived_restaurants=len(payload['restaurants']),
                  archived_menu_rows=len(payload['original_menus']),
                  zip_source_listed_rows=sum(m['price_status'] == 'source_listed' for m in payload['original_menus']),
                  active_reviewed_menu_variants=len(payload['menus']),
                  active_unique_zip_menu_rows=len({m['zip_menu_row'] for m in payload['menu_evidence']}),
                  restaurants_with_reviewed_menus=len({m['restaurant_id'] for m in payload['menus']}),
                  remaining_zip_menu_rows=len(payload['original_menus']) - len({m['zip_menu_row'] for m in payload['menu_evidence']}),
                  corrected_zip_menu_rows=sorted({m['zip_menu_row'] for m in payload['menu_evidence'] if m['price_correction']}),
                  price_status='source_listed', current_price_status='unknown',
                  backup_before_import=str(backup_file))
    (DEFAULT_RELEASE / 'reports/zip_import_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    import_zip()
