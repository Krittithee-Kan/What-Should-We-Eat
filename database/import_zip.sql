INSERT INTO audit.zip_snapshots(sha256,filename,manifest,source_rights,verification_audit)
SELECT payload->>'snapshot_sha256',payload->>'filename',payload->'manifest',
       payload->'source_rights',payload->'verification_audit' FROM zip_incoming
ON CONFLICT (sha256) DO NOTHING;

INSERT INTO audit.zip_rows(snapshot_sha256,record_type,row_number,record)
SELECT payload->>'snapshot_sha256','restaurant',n::integer,r
FROM zip_incoming,jsonb_array_elements(payload->'restaurants') WITH ORDINALITY AS x(r,n)
UNION ALL
SELECT payload->>'snapshot_sha256','menu',n::integer,r
FROM zip_incoming,jsonb_array_elements(payload->'original_menus') WITH ORDINALITY AS x(r,n)
ON CONFLICT (snapshot_sha256,record_type,row_number) DO NOTHING;

UPDATE public.menu_items SET active=false WHERE dataset_key='zip-v1.11-real';
INSERT INTO public.menu_items(id,restaurant_id,dish,variant,dish_type,cuisine,price_thb,dataset_key,active)
SELECT x.id,x.restaurant_id,x.dish,x.variant,x.dish_type,x.cuisine,x.price_thb,'zip-v1.11-real',true
FROM zip_incoming,jsonb_to_recordset(payload->'menus')
AS x(id text,restaurant_id text,dish text,variant text,dish_type text,cuisine text,price_thb numeric)
ON CONFLICT (id) DO UPDATE SET restaurant_id=EXCLUDED.restaurant_id,dish=EXCLUDED.dish,
 variant=EXCLUDED.variant,dish_type=EXCLUDED.dish_type,cuisine=EXCLUDED.cuisine,
 price_thb=EXCLUDED.price_thb,dataset_key=EXCLUDED.dataset_key,active=true;

INSERT INTO audit.menu_evidence(menu_item_id,record)
SELECT m->>'menu_item_id',m FROM zip_incoming,jsonb_array_elements(payload->'menu_evidence') m
ON CONFLICT (menu_item_id) DO UPDATE SET record=EXCLUDED.record;
INSERT INTO audit.sources(source_id,record)
SELECT s->>'source_id',s FROM zip_incoming,jsonb_array_elements(payload->'sources') s
ON CONFLICT (source_id) DO UPDATE SET record=EXCLUDED.record;
INSERT INTO audit.import_runs(dataset_key,snapshot_sha256,restaurants,menu_items)
SELECT 'zip-v1.11-real',payload->>'snapshot_sha256',
 jsonb_array_length(payload->'restaurants'),jsonb_array_length(payload->'menus') FROM zip_incoming;
