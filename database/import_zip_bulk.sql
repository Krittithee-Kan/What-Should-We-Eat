INSERT INTO public.zip_restaurants(source_id,name_en,canonical_restaurant_id,mapping_record)
SELECT x.source_id,x.name_en,x.canonical_restaurant_id,x.mapping_record
FROM bulk_incoming,jsonb_to_recordset(payload->'restaurants')
AS x(source_id text,name_en text,canonical_restaurant_id text,mapping_record jsonb)
ON CONFLICT(source_id) DO UPDATE SET name_en=EXCLUDED.name_en,
 canonical_restaurant_id=EXCLUDED.canonical_restaurant_id,mapping_record=EXCLUDED.mapping_record;

INSERT INTO public.zip_menu_catalog
SELECT x.* FROM bulk_incoming,jsonb_to_recordset(payload->'catalog')
AS x(id text,source_restaurant_id text,source_row integer,dish text,variant text,dish_type text,cuisine text,
 price_thb numeric,price_type text,price_scope text,price_status text,sales_channel text,checked_at text,
 source_url text,price_source_url text,name_method text,record jsonb)
ON CONFLICT(id) DO UPDATE SET dish=EXCLUDED.dish,variant=EXCLUDED.variant,dish_type=EXCLUDED.dish_type,
 cuisine=EXCLUDED.cuisine,price_thb=EXCLUDED.price_thb,price_type=EXCLUDED.price_type,
 price_scope=EXCLUDED.price_scope,price_status=EXCLUDED.price_status,sales_channel=EXCLUDED.sales_channel,
 name_method=EXCLUDED.name_method,record=EXCLUDED.record;

UPDATE public.menu_items SET active=false WHERE dataset_key='zip-v1.11-bulk';
INSERT INTO public.menu_items(id,restaurant_id,dish,variant,dish_type,cuisine,price_thb,dataset_key,active)
SELECT x.id,x.restaurant_id,x.dish,x.variant,x.dish_type,x.cuisine,x.price_thb,'zip-v1.11-bulk',true
FROM bulk_incoming,jsonb_to_recordset(payload->'menus')
AS x(id text,restaurant_id text,dish text,variant text,dish_type text,cuisine text,price_thb numeric)
ON CONFLICT(id) DO UPDATE SET dish=EXCLUDED.dish,variant=EXCLUDED.variant,dish_type=EXCLUDED.dish_type,
 cuisine=EXCLUDED.cuisine,price_thb=EXCLUDED.price_thb,restaurant_id=EXCLUDED.restaurant_id,active=true;
INSERT INTO audit.menu_evidence(menu_item_id,record)
SELECT m->>'menu_item_id',m FROM bulk_incoming,jsonb_array_elements(payload->'menu_evidence') m
ON CONFLICT(menu_item_id) DO UPDATE SET record=EXCLUDED.record;
INSERT INTO audit.sources(source_id,record)
SELECT s->>'source_id',s FROM bulk_incoming,jsonb_array_elements(payload->'sources') s
ON CONFLICT(source_id) DO NOTHING;
INSERT INTO audit.import_runs(dataset_key,snapshot_sha256,restaurants,menu_items)
SELECT 'zip-v1.11-bulk',payload->>'snapshot_sha256',jsonb_array_length(payload->'restaurants'),
 jsonb_array_length(payload->'menus') FROM bulk_incoming;
