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
