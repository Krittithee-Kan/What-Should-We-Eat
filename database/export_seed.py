"""Export the active catalog to the shared seed, excluding private account/audit data.

Run: python3 database/export_seed.py
"""
import sys,json,hashlib
from pathlib import Path
from datetime import datetime,timezone

def main():
    ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'database'/'seed'
    sys.path.insert(0,str(ROOT/'database'))
    import manage
    OUT.mkdir(exist_ok=True)
    queries={
     'public.parent_locations': 'SELECT * FROM public.parent_locations ORDER BY id',
     'public.cuisines': 'SELECT * FROM public.cuisines ORDER BY id',
     'public.dish_types': 'SELECT * FROM public.dish_types ORDER BY id',
     'public.restaurants': 'SELECT id,name,branch_name,parent_location_id,latitude,longitude,location_accuracy,dataset_key,active FROM public.restaurants WHERE active ORDER BY id',
     'public.menu_items': 'SELECT m.* FROM public.menu_items m JOIN public.restaurants r ON r.id=m.restaurant_id WHERE m.active AND r.active ORDER BY m.id',
     'public.zip_restaurants': "SELECT z.* FROM public.zip_restaurants z WHERE EXISTS(SELECT 1 FROM public.zip_menu_catalog m WHERE m.source_restaurant_id=z.source_id AND m.price_scope='brand') ORDER BY source_id",
     'public.zip_menu_catalog': "SELECT * FROM public.zip_menu_catalog WHERE price_scope='brand' ORDER BY id",
     'audit.restaurant_evidence': 'SELECT e.* FROM audit.restaurant_evidence e JOIN public.restaurants r ON r.id=e.restaurant_id WHERE r.active ORDER BY e.restaurant_id',
     'audit.menu_evidence': 'SELECT e.* FROM audit.menu_evidence e JOIN public.menu_items m ON m.id=e.menu_item_id JOIN public.restaurants r ON r.id=m.restaurant_id WHERE m.active AND r.active ORDER BY e.menu_item_id',
     'audit.sources': 'SELECT * FROM audit.sources ORDER BY source_id',
     'public.restaurant_area_assignments': 'SELECT a.* FROM public.restaurant_area_assignments a JOIN public.restaurants r ON r.id=a.restaurant_id WHERE r.active ORDER BY a.restaurant_id',
    }
    statement="BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SELECT jsonb_build_object("+','.join("'"+table+"',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]'::jsonb) FROM ("+q+") x)" for table,q in queries.items())+"); COMMIT;"
    data=json.loads(manage.sql(statement))
    assert data['public.restaurants'], 'Refusing to replace the shared seed with an empty catalog'
    restaurant_count=len(data['public.restaurants']); menu_count=len(data['public.menu_items'])
    # Export only presentation facts and compact public provenance. No raw evidence,
    # user/account tables, local paths, edit/import histories or credentials.
    common={'source_id','source_ids','source_url','source_urls','price_source_url','checked_at','source_published_at','source_publication_date','current_price_status','current_operation_status','verification_status','name_method','reuse_status','license','attribution','source_type','evidence_status','original_evidence_status'}
    keys={
     'audit.restaurant_evidence':common|{'restaurant_categories','cuisine_types','inside_university','location_accuracy','location_verification_status'},
     'audit.menu_evidence':common|{'price_type','price_status','price_scope','sales_channel','tax_included','service_charge_percent','original_price_thb'},
     'audit.sources':common,
     'public.restaurant_area_assignments':{'restaurant_id','area_id','method','source_url','reason'},
     'public.zip_menu_catalog':common|{'price_type','price_status','price_scope','sales_channel'},
    }
    for table,rows in data.items():
     for row in rows:
      if table in keys:
       original=row['record']
       row['record']={k:v for k,v in original.items() if k in keys[table]}
       if table=='audit.menu_evidence':
        evidence=original.get('evidence') or {}
        observed=original.get('source_observation_date') or evidence.get('source_observation_date')
        if observed:row['record']['source_publication_date']=observed
        status=original.get('original_evidence_status') or evidence.get('original_evidence_status')
        if status:row['record']['original_evidence_status']=status
      if table=='public.zip_restaurants':row['mapping_record']={'method':'published_catalog_snapshot'}
    # The current upstream app supports Italian; include its reference value for new menus.
    if not any(row['id']=='italian' for row in data['public.cuisines']):
     data['public.cuisines'].append({'id':'italian','label':'Italian'})
    # Retain only source records referenced by the exported restaurant/menu metadata.
    source_ids=set()
    for table in ('audit.restaurant_evidence','audit.menu_evidence'):
     for row in data[table]:
      record=row['record']
      if isinstance(record.get('source_id'),str):source_ids.add(record['source_id'])
      if isinstance(record.get('source_ids'),list):source_ids.update(record['source_ids'])
    data['audit.sources']=[row for row in data['audit.sources'] if row['source_id'] in source_ids]
    
    def literal(value):
     if value is None:return 'NULL'
     if isinstance(value,bool):return 'true' if value else 'false'
     if isinstance(value,(int,float)):return str(value)
     if isinstance(value,(dict,list)):return "'"+json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).replace("'","''")+"'::jsonb"
     return "'"+value.replace("'","''")+"'"
    lines=[f'-- Active restaurant catalog, captured {datetime.now(timezone.utc).date()}. See README.md and ../SOURCES.md.',
     f'-- {restaurant_count:,} restaurants, {menu_count:,} branch menu items; brand menus are separate.',
     '-- Inserts missing IDs only: reruns preserve existing records and user edits.',
     'BEGIN;', 'SET LOCAL standard_conforming_strings = on;']
    for table in queries:
     rows=data[table]
     if not rows:continue
     cols=list(rows[0]);assert all(set(row)==set(cols) for row in rows)
     lines+=['',f'-- {table}: {len(rows)} rows',f'INSERT INTO {table} ({", ".join(cols)}) VALUES']
     lines.append(',\n'.join('('+', '.join(literal(row[col]) for col in cols)+')' for row in rows))
     lines.append('ON CONFLICT DO NOTHING;')
    lines+=['','COMMIT;','']
    body='\n'.join(lines)
    for key,value in manage.config().items():
     if ('PASSWORD' in key or key=='DATABASE_URL') and value:assert value not in body
    assert '/Users/' not in body and 'file://' not in body
    p=OUT/'catalog.sql';p.write_text(body)
    manifest={'captured_at':datetime.now(timezone.utc).isoformat(),'restaurants':restaurant_count,'branch_menu_items':menu_count,
     'separate_brand_menu_rows':len(data['public.zip_menu_catalog']),
     'unknown_branch_prices':sum(row['price_thb'] is None for row in data['public.menu_items']),
     'area_counts':{},'files':{'catalog.sql':hashlib.sha256(p.read_bytes()).hexdigest()},
     'table_counts':{t:len(rows) for t,rows in data.items()}}
    for row in data['public.restaurant_area_assignments']:manifest['area_counts'][row['area_id']]=manifest['area_counts'].get(row['area_id'],0)+1
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print(json.dumps(manifest,indent=2));print('SQL bytes:',p.stat().st_size)

if __name__ == "__main__":
    main()
