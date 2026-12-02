BEGIN;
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
CREATE TABLE IF NOT EXISTS public.zip_restaurants (
  source_id text PRIMARY KEY,
  name_en text,
  canonical_restaurant_id text REFERENCES public.restaurants(id),
  mapping_record jsonb NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS public.zip_menu_catalog (
  id text PRIMARY KEY,
  source_restaurant_id text NOT NULL REFERENCES public.zip_restaurants(source_id),
  source_row integer NOT NULL UNIQUE,
  dish text NOT NULL,
  variant text,
  dish_type text NOT NULL REFERENCES public.dish_types(id),
  cuisine text NOT NULL REFERENCES public.cuisines(id),
  price_thb numeric CHECK (price_thb >= 0 AND price_thb = trunc(price_thb)
    AND price_thb::text NOT IN ('NaN','Infinity','-Infinity')),
  price_type text NOT NULL CHECK (price_type IN ('exact','starting_at','promotion','unknown')),
  price_scope text NOT NULL CHECK (price_scope IN ('branch','brand')),
  price_status text NOT NULL CHECK (price_status IN ('source_listed','unpriced')),
  sales_channel text NOT NULL CHECK (sales_channel IN ('dine_in','takeaway','delivery','unknown')),
  checked_at text,
  source_url text,
  price_source_url text,
  name_method text NOT NULL,
  record jsonb NOT NULL,
  CHECK (price_status <> 'unpriced' OR price_thb IS NULL)
);
CREATE OR REPLACE VIEW public.brand_menu_items AS
SELECT m.id, r.name_en AS chain_name, m.dish, m.variant, m.dish_type, m.cuisine,
       m.price_thb, m.price_type, m.price_status, m.sales_channel,
       m.source_restaurant_id, m.source_url, m.checked_at
FROM public.zip_menu_catalog m
JOIN public.zip_restaurants r ON r.source_id=m.source_restaurant_id
WHERE m.price_scope='brand';
CREATE OR REPLACE VIEW public.map_catalog AS
SELECT a.*, r.parent_location_id,
       e.record->'restaurant_categories' AS restaurant_categories,
       e.record->'cuisine_types' AS cuisine_types,
       e.record->'inside_university' AS inside_university,
       coalesce((SELECT jsonb_agg(to_jsonb(b) ORDER BY b.id)
         FROM public.brand_menu_items b
         JOIN public.zip_restaurants z ON z.source_id=b.source_restaurant_id
         WHERE z.canonical_restaurant_id=a.id),'[]'::jsonb) AS brand_menu,
       (SELECT jsonb_build_array(x.area_id) FROM public.restaurant_area_assignments x
         WHERE x.restaurant_id=a.id) AS area_groups
FROM public.app_restaurants a
JOIN public.restaurants r ON r.id=a.id
LEFT JOIN audit.restaurant_evidence e ON e.restaurant_id=a.id;
GRANT SELECT ON public.zip_restaurants,public.zip_menu_catalog,public.brand_menu_items TO wswe_app;
COMMIT;
