-- The manager supplies one JSON document in the temporary incoming table.
-- All modifications are committed together by the surrounding transaction.
INSERT INTO public.parent_locations(id, name)
SELECT x.id, x.name FROM incoming,
jsonb_to_recordset(payload->'parents') AS x(id text, name text)
ON CONFLICT (id) DO UPDATE SET name=EXCLUDED.name;

UPDATE public.menu_items SET active=false WHERE dataset_key='salaya-real';
UPDATE public.restaurants SET active=false WHERE dataset_key='salaya-real';
INSERT INTO public.restaurants(id,name,branch_name,parent_location_id,latitude,longitude,location_accuracy,dataset_key,active)
SELECT x.id,x.name,x.branch_name,x.parent_location_id,x.latitude,x.longitude,x.location_accuracy,'salaya-real',true
FROM incoming, jsonb_to_recordset(payload->'restaurants')
AS x(id text,name text,branch_name text,parent_location_id text,latitude double precision,longitude double precision,location_accuracy text)
ON CONFLICT (id) DO UPDATE SET
 name=EXCLUDED.name, branch_name=EXCLUDED.branch_name,
 parent_location_id=EXCLUDED.parent_location_id, latitude=EXCLUDED.latitude,
 longitude=EXCLUDED.longitude, location_accuracy=EXCLUDED.location_accuracy,
 dataset_key=EXCLUDED.dataset_key, active=true;

INSERT INTO public.menu_items(id,restaurant_id,dish,variant,dish_type,cuisine,price_thb,dataset_key,active)
SELECT x.id,x.restaurant_id,x.dish,x.variant,x.dish_type,x.cuisine,x.price_thb,'salaya-real',true
FROM incoming, jsonb_to_recordset(payload->'menus')
AS x(id text,restaurant_id text,dish text,variant text,dish_type text,cuisine text,price_thb numeric)
ON CONFLICT (id) DO UPDATE SET restaurant_id=EXCLUDED.restaurant_id,dish=EXCLUDED.dish,
 variant=EXCLUDED.variant,dish_type=EXCLUDED.dish_type,cuisine=EXCLUDED.cuisine,
 price_thb=EXCLUDED.price_thb,dataset_key=EXCLUDED.dataset_key,active=true;

INSERT INTO audit.restaurant_evidence(restaurant_id,record)
SELECT r->>'restaurant_id',r FROM incoming,jsonb_array_elements(payload->'restaurant_evidence') r
ON CONFLICT (restaurant_id) DO UPDATE SET record=EXCLUDED.record;
INSERT INTO audit.menu_evidence(menu_item_id,record)
SELECT m->>'menu_item_id',m FROM incoming,jsonb_array_elements(payload->'menu_evidence') m
ON CONFLICT (menu_item_id) DO UPDATE SET record=EXCLUDED.record;
INSERT INTO audit.sources(source_id,record)
SELECT s->>'source_id',s FROM incoming,jsonb_array_elements(payload->'sources') s
ON CONFLICT (source_id) DO UPDATE SET record=EXCLUDED.record;
INSERT INTO audit.import_runs(dataset_key,snapshot_sha256,restaurants,menu_items)
SELECT 'salaya-real',payload->>'snapshot_sha256',
 jsonb_array_length(payload->'restaurants'),jsonb_array_length(payload->'menus') FROM incoming;
