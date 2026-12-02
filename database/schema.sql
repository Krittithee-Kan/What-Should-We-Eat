BEGIN;
CREATE SCHEMA IF NOT EXISTS audit;
REVOKE ALL ON SCHEMA audit FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

CREATE OR REPLACE FUNCTION public.campus_distance_km(lat double precision, lon double precision)
RETURNS double precision LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
  SELECT 6371.0088 * 2 * asin(least(1.0, sqrt(
    power(sin(radians(lat - 13.79437473) / 2), 2)
    + cos(radians(13.79437473)) * cos(radians(lat))
    * power(sin(radians(lon - 100.32180011) / 2), 2)
  )));
$$;

CREATE TABLE IF NOT EXISTS public.parent_locations (
  id text PRIMARY KEY,
  name text NOT NULL CHECK (btrim(name) <> '')
);
CREATE TABLE IF NOT EXISTS public.cuisines (
  id text PRIMARY KEY,
  label text NOT NULL
);
INSERT INTO public.cuisines VALUES
 ('thai','Thai'),('japanese','Japanese'),('chinese','Chinese'),
 ('korean','Korean'),('western','Western'),('other','Other'),('italian','Italian')
ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label;
CREATE TABLE IF NOT EXISTS public.dish_types (
  id text PRIMARY KEY,
  label text NOT NULL
);
INSERT INTO public.dish_types VALUES
 ('rice','Rice'),('noodles','Noodles'),('soup','Soup'),('curry','Curry'),
 ('sushi','Sushi'),('shabu','Shabu'),('bbq','BBQ'),('seafood','Seafood'),
 ('salad','Salad'),('fast food','Fast food'),('snacks','Snacks'),
 ('bakery','Bakery'),('dessert','Dessert'),('drinks','Drinks'),('other','Other')
ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label;

CREATE TABLE IF NOT EXISTS public.restaurants (
  id text PRIMARY KEY,
  name text NOT NULL CHECK (btrim(name) <> ''),
  branch_name text,
  parent_location_id text REFERENCES public.parent_locations(id),
  latitude double precision NOT NULL CHECK (latitude BETWEEN -90 AND 90),
  longitude double precision NOT NULL CHECK (longitude BETWEEN -180 AND 180),
  location_accuracy text NOT NULL,
  distance_from_university_km double precision
    GENERATED ALWAYS AS (public.campus_distance_km(latitude, longitude)) STORED,
  dataset_key text NOT NULL DEFAULT 'manual',
  active boolean NOT NULL DEFAULT true,
  CHECK (distance_from_university_km <= 10.0)
);
CREATE INDEX IF NOT EXISTS restaurants_parent_idx ON public.restaurants(parent_location_id);
CREATE INDEX IF NOT EXISTS restaurants_distance_idx ON public.restaurants(distance_from_university_km) WHERE active;

CREATE TABLE IF NOT EXISTS public.menu_items (
  id text PRIMARY KEY,
  restaurant_id text NOT NULL REFERENCES public.restaurants(id),
  dish text NOT NULL CHECK (btrim(dish) <> ''),
  variant text,
  dish_type text NOT NULL REFERENCES public.dish_types(id),
  cuisine text NOT NULL REFERENCES public.cuisines(id),
  price_thb numeric CONSTRAINT menu_items_whole_baht CHECK (
    price_thb > 0 AND price_thb = trunc(price_thb)
    AND price_thb::text NOT IN ('NaN','Infinity','-Infinity')),
  dataset_key text NOT NULL DEFAULT 'manual',
  active boolean NOT NULL DEFAULT true
);
-- Upgrade only the initial schema created by this setup, without rounding data.
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public'
      AND table_name='menu_items' AND column_name='price_thb' AND data_type='integer') THEN
    DROP VIEW IF EXISTS public.map_catalog;
    DROP VIEW IF EXISTS public.app_restaurants;
    ALTER TABLE public.menu_items ALTER COLUMN price_thb TYPE numeric USING price_thb::numeric;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='public.menu_items'::regclass
      AND conname='menu_items_whole_baht') THEN
    ALTER TABLE public.menu_items ADD CONSTRAINT menu_items_whole_baht CHECK (
      price_thb > 0 AND price_thb = trunc(price_thb)
      AND price_thb::text NOT IN ('NaN','Infinity','-Infinity'));
  END IF;
END $$;
CREATE INDEX IF NOT EXISTS menu_items_filter_idx ON public.menu_items(cuisine, dish_type, price_thb) WHERE active;
CREATE INDEX IF NOT EXISTS menu_items_restaurant_idx ON public.menu_items(restaurant_id) WHERE active;

CREATE TABLE IF NOT EXISTS audit.restaurant_evidence (
  restaurant_id text PRIMARY KEY REFERENCES public.restaurants(id),
  record jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.menu_evidence (
  menu_item_id text PRIMARY KEY REFERENCES public.menu_items(id),
  record jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.sources (
  source_id text PRIMARY KEY,
  record jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.import_runs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  imported_at timestamptz NOT NULL DEFAULT now(),
  dataset_key text NOT NULL,
  snapshot_sha256 text NOT NULL,
  restaurants integer NOT NULL,
  menu_items integer NOT NULL
);

CREATE TABLE IF NOT EXISTS audit.zip_snapshots (
  sha256 text PRIMARY KEY,
  filename text NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now(),
  manifest jsonb NOT NULL,
  source_rights jsonb NOT NULL,
  verification_audit jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.zip_rows (
  snapshot_sha256 text NOT NULL REFERENCES audit.zip_snapshots(sha256),
  record_type text NOT NULL CHECK (record_type IN ('restaurant','menu')),
  row_number integer NOT NULL CHECK (row_number > 0),
  record jsonb NOT NULL,
  PRIMARY KEY (snapshot_sha256,record_type,row_number)
);

CREATE OR REPLACE VIEW public.app_restaurants AS
SELECT r.id, r.name, r.branch_name,
       p.name AS parent_location,
       r.latitude, r.longitude, r.location_accuracy,
       r.distance_from_university_km,
       coalesce((
         SELECT jsonb_agg(jsonb_build_object(
           'id', m.id, 'dish', m.dish, 'variant', m.variant,
           'dish_type', m.dish_type, 'cuisine', m.cuisine, 'price_thb', m.price_thb,
           'price_status', e.record->>'price_status',
           'price_type', coalesce(e.record->>'price_type','exact'),
           'price_scope', coalesce(e.record->>'price_scope','branch'),
           'name_method', e.record->>'name_method',
           'current_price_status', e.record->>'current_price_status',
           'verification_status', e.record->>'verification_status',
           'sales_channel', e.record->>'sales_channel',
           'checked_at', e.record->>'checked_at',
           'source_id', e.record->>'source_id'
         ) ORDER BY m.id)
         FROM public.menu_items m
         LEFT JOIN audit.menu_evidence e ON e.menu_item_id=m.id
         WHERE m.restaurant_id = r.id AND m.active
       ), '[]'::jsonb) AS menu
FROM public.restaurants r
LEFT JOIN public.parent_locations p ON p.id = r.parent_location_id
WHERE r.active;

-- Explicit discovery areas are curated separately from original place evidence.
CREATE TABLE IF NOT EXISTS public.restaurant_area_assignments (
  restaurant_id text PRIMARY KEY REFERENCES public.restaurants(id),
  area_id text NOT NULL CHECK (area_id IN ('campus','canteens','entrances',
    'tang_sin','market_station','fourth_one','central_salaya','other')),
  record jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.area_assignment_batches (
  snapshot_sha256 text PRIMARY KEY,
  dataset_key text NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now(),
  manifest jsonb NOT NULL
);

-- Only the metadata needed by the existing map's category/area presentation.
-- The application role cannot access the original evidence records directly.
CREATE OR REPLACE VIEW public.map_catalog AS
SELECT a.*, r.parent_location_id,
       e.record->'restaurant_categories' AS restaurant_categories,
       e.record->'cuisine_types' AS cuisine_types,
       e.record->'inside_university' AS inside_university,
       '[]'::jsonb AS brand_menu,
       (SELECT jsonb_build_array(x.area_id) FROM public.restaurant_area_assignments x
         WHERE x.restaurant_id=a.id) AS area_groups
FROM public.app_restaurants a
JOIN public.restaurants r ON r.id=a.id
LEFT JOIN audit.restaurant_evidence e ON e.restaurant_id=a.id;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wswe_app') THEN
    CREATE ROLE wswe_app LOGIN;
  END IF;
END $$;
GRANT CONNECT ON DATABASE what_should_we_eat TO wswe_app;
GRANT USAGE ON SCHEMA public TO wswe_app;
GRANT SELECT ON public.app_restaurants, public.map_catalog, public.cuisines, public.dish_types TO wswe_app;
COMMIT;
