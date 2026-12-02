"""Import the user's real ZIP as recorded, without new source verification.

All 880 source rows are normalized. Existing reviewed corrections are preserved.
Only mapped branch menu rows enter the map picker; brand menus stay separate.
"""
import csv
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from manage import DEFAULT_RELEASE, HERE, backup, literal, sql

BULK = DEFAULT_RELEASE / 'zip-import/bulk'


def hash_id(prefix, value):
    return prefix + hashlib.sha256(value.encode()).hexdigest()[:20]


def classify(row, label):
    """Collector classification of existing text, never a merchant/dietary claim."""
    text = label.lower()
    cat = row['category']
    if cat in {'ไวน์','เบียร์','ค็อกเทล','เครื่องดื่ม','เครื่องดื่มไม่มีแอลกอฮอล์','กาแฟ','Drink','Coffee','Tea','Signature drink'}:
        dish_type='drinks'
    elif cat in {'ของหวาน','ไอศกรีม','ขนมไทย'}: dish_type='dessert'
    elif cat=='เบเกอรี': dish_type='bakery'
    elif cat=='ซาลาเปา': dish_type='snacks'
    elif cat in {'ราเมน','ก๋วยเตี๋ยว','เส้น','Pasta'}: dish_type='noodles'
    elif cat in {'สลัด','Salad'}: dish_type='salad'
    elif cat in {'ข้าว','อาหารจานเดียว','Rice'}: dish_type='rice'
    elif cat in {'สุกี้'}: dish_type='shabu'
    elif cat in {'Soup'}: dish_type='soup'
    else:
        rules=[('sushi',r'\bsushi\b|sashimi'),('shabu',r'\bshabu\b|\bsuki\b'),
               ('bbq',r'\bbbq\b'),('salad',r'\bsalad\b|\blarb\b|nicoise|caprese'),
               ('soup',r'\bsoup\b|tom yum|galanga|bouillabaisse'),
               ('curry',r'\bcurry\b|massaman|panang|khua kling'),
               ('noodles',r'noodle|spaghetti|pasta|penne|rigatoni|fettuccine|lasagna|risotto|macaroni|pad thai'),
               ('fast food',r'burger|pizza|sandwich'),('rice',r'\brice\b'),
               ('drinks',r'coffee|tea\b|juice|smoothie|cocoa|soda|latte|espresso|cappuccino'),
               ('dessert',r'cake|ice cream|panna cotta|caramel|macaron|brownie|parfait|sorbet|choux'),
               ('bakery',r'\bbread\b|croissant|scone'),
               ('seafood',r'shrimp|prawn|sea bass|scallop|mussel|salmon|squid|crab|fish|oyster|octopus|clam')]
        dish_type=next((kind for kind,pattern in rules if re.search(pattern,text)),
                       'snacks' if cat in {'ของกินเล่น','อาหารทานเล่น','อาหารทอด','ทานเล่น','Snack','ออเดิร์ฟ'} else 'other')
    rid=row['restaurant_id']
    if rid in {'gj-hachiban','salaya-007','mots-2025-058'}:cuisine='japanese'
    elif rid in {'salaya-010','gj-tanpor'}:cuisine='chinese'
    elif rid=='mots-2025-034':cuisine='korean'
    elif 'อาหารไทย' in cat or rid in {'salaya-005','mots-2025-024','web-hia-por-noodle'}:cuisine='thai'
    elif 'อาหารยุโรป' in cat or cat in {'พิซซ่า','Pasta','Wrap','Brunch'}:cuisine='western'
    else:cuisine='other'
    return dish_type,cuisine


VARIANTS={'12 ชิ้น':'12 pieces','3 ชิ้น':'3 pieces','4 ชิ้น':'4 pieces','6 ชิ้น':'6 pieces','8 ชิ้น':'8 pieces',
 'ชุดพร้อมเครื่องดื่มราคาไม่เกิน 60 บาท':'Set with a drink priced at up to THB 60',
 'ชุดเสิร์ฟพร้อมเนย แยมเบอร์รี และวิปครีม':'Set with butter, berry jam and whipped cream',
 'ต่อคน / 90 นาที':'Per person / 90 minutes','รสชาติหมุนเวียน':'Rotating flavors',
 'ราคาต่อชิ้น':'Per piece','ราคาเริ่มต้น':'Starting price','หมุนเวียน':'Rotating selection',
 'เอ็นและสะไบนาง':'Tendon and tripe'}
BRANDS={'salaya-010','gj-tanpor','gj-hachiban','gj-kfc','gj-jones-salad'}


def price_fields(row):
    if row['price_status']=='unpriced':return None,'unknown'
    if row['price_status']!='source_listed':raise ValueError('Synthetic prices are not allowed.')
    if not row['price']:return None,'unknown'
    p=Decimal(row['price'])
    if not p.is_finite() or p<0 or p!=p.to_integral_value():raise ValueError('Invalid or fractional ZIP price.')
    kind='promotion' if row['price_type']=='promotion' else 'starting_at' if row['price_type']=='starting_at' or row['variant']=='ราคาเริ่มต้น' else 'exact'
    return int(p),kind


def prepare():
    review=json.loads((DEFAULT_RELEASE/'zip-import/menu_review.json').read_text())
    raw=Path(review['zip_file']).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=review['zip_sha256']:raise ValueError('Unexpected ZIP checksum.')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def rows(name):return list(csv.DictReader(io.StringIO(z.read('app_v1_real/'+name).decode('utf-8-sig'))))
        restaurants,menus=rows('restaurants.csv'),rows('menu_items.csv')
    labels=json.loads((BULK/'english_labels.json').read_text())
    mappings=json.loads((BULK/'id_mapping.json').read_text())
    mapping={m['source_restaurant_id']:m for m in mappings}
    corrections={m['zip_menu_row']:m for m in review['menus']}
    if len(menus)!=880 or len(restaurants)!=200:raise ValueError('Unexpected ZIP counts.')
    rs=[]
    for r in restaurants:
        match=mapping.get(r['restaurant_id'])
        name=match['name_en'] if match else r['name'] if not re.search('[\u0e00-\u0e7f]',r['name']) else None
        rs.append(dict(source_id=r['restaurant_id'],name_en=name,
                       canonical_restaurant_id=match['canonical_restaurant_id'] if match else None,
                       mapping_record=match or {}))
    catalog=[];active=[];evidence=[];sources={}
    for n,row in enumerate(menus,1):
        label=labels[str(n)]
        if label['original_item_name']!=row['item_name']:raise ValueError('English label refers to another ZIP row.')
        dish=label['dish'];variant=VARIANTS.get(row['variant'],row['variant']) or None
        if re.search('[\u0e00-\u0e7f]',dish+(variant or '')):raise ValueError('Untranslated public menu label.')
        price,price_type=price_fields(row)
        category,cuisine=classify(row,dish)
        scope='brand' if row['restaurant_id'] in BRANDS else 'branch'
        channel='delivery' if row['category']=='เมนูเดลิเวอรี' else 'dine_in' if row['price_type']=='dine_in' else 'unknown'
        correction=corrections.get(n)
        if correction:
            price=correction['price_thb'];dish=correction['dish'];category=correction['dish_type'];cuisine=correction['cuisine']
        mid=hash_id('zip-bulk-',review['zip_sha256']+':'+str(n))
        record=dict(original_zip_row=row,zip_sha256=review['zip_sha256'],source_row=n,
                    verification_status='imported_as_recorded_not_rechecked',current_price_status='unknown',
                    imported_by_request='Use all existing ZIP menus without further source checks.',
                    classification_method='collector_text_classification',name_method=label['name_method'],
                    original_price_thb=row['price'],known_correction=correction,
                    vegetarian_status=None,halal_status=None)
        entry=dict(id=mid,source_restaurant_id=row['restaurant_id'],source_row=n,dish=dish,variant=variant,
                   dish_type=category,cuisine=cuisine,price_thb=price,price_type=price_type,price_scope=scope,
                   price_status=row['price_status'],sales_channel=channel,checked_at=row['checked_at'] or None,
                   source_url=row['source_url'] or None,price_source_url=row['price_source_url'] or None,
                   name_method=label['name_method'],record=record)
        catalog.append(entry)
        # Existing reviewed variants remain active and keep their IDs/corrections.
        match=mapping.get(row['restaurant_id'])
        if not match or scope=='brand' or correction or n==674:continue
        sid=hash_id('zip-source-',row['price_source_url'] or row['source_url'])
        active.append(dict(id=mid,restaurant_id=match['canonical_restaurant_id'],dish=dish,variant=variant,
                           dish_type=category,cuisine=cuisine,price_thb=price if price!=0 else None))
        evidence.append(dict(record,menu_item_id=mid,restaurant_id=match['canonical_restaurant_id'],source_id=sid,
                             source_url=row['source_url'],checked_at=row['checked_at'],price_status=row['price_status'],
                             price_scope=scope,price_type=price_type,sales_channel=channel))
        sources[sid]=dict(source_id=sid,source_url=row['source_url'],price_source_url=row['price_source_url'],
                          checked_at=row['checked_at'],verification_status='zip_metadata_retained_not_rechecked')
    return dict(snapshot_sha256=review['zip_sha256'],restaurants=rs,catalog=catalog,
                menus=active,menu_evidence=evidence,sources=list(sources.values()))


def run():
    payload=prepare();before=backup()
    sql((HERE/'bulk_schema.sql').read_text())
    sql('SET standard_conforming_strings=on; BEGIN; SELECT pg_advisory_xact_lock(774301);\n'
        'CREATE TEMP TABLE bulk_incoming(payload jsonb) ON COMMIT DROP;\n'
        'INSERT INTO bulk_incoming VALUES ('+literal(json.dumps(payload,ensure_ascii=False,allow_nan=False))
        +'::jsonb);\n'+(HERE/'import_zip_bulk.sql').read_text()+'\nCOMMIT;')
    for key,name in [('catalog','menu_items.json'),('restaurants','restaurants.json')]:
        (BULK/name).write_text(json.dumps(payload[key],ensure_ascii=False,indent=2)+'\n')
    report=json.loads(sql("""SELECT json_build_object(
      'zip_menu_rows',(SELECT count(*) FROM public.zip_menu_catalog),
      'source_listed_rows',(SELECT count(*) FROM public.zip_menu_catalog WHERE price_status='source_listed'),
      'unpriced_rows',(SELECT count(*) FROM public.zip_menu_catalog WHERE price_status='unpriced'),
      'brand_menu_rows',(SELECT count(*) FROM public.brand_menu_items),
      'map_restaurants',(SELECT count(*) FROM public.app_restaurants),
      'app_menu_variants',(SELECT count(*) FROM public.menu_items WHERE active),
      'app_priced_menu_variants',(SELECT count(*) FROM public.menu_items WHERE active AND price_thb IS NOT NULL),
      'app_exact_price_variants',(SELECT count(*) FROM public.menu_items m JOIN audit.menu_evidence e ON e.menu_item_id=m.id WHERE m.active AND m.price_thb IS NOT NULL AND e.record->>'price_type'='exact'),
      'app_restaurants_with_menus',(SELECT count(DISTINCT restaurant_id) FROM public.menu_items WHERE active)
    );"""))
    report.update(backup_before_import=str(before),source_reverification_performed=False,
                  original_zip_sha256=payload['snapshot_sha256'])
    (DEFAULT_RELEASE/'reports/zip_bulk_import_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':run()
