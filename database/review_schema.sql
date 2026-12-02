BEGIN;

CREATE TABLE IF NOT EXISTS public.restaurant_reviews (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  restaurant_id text NOT NULL REFERENCES public.restaurants(id) ON DELETE CASCADE,
  user_id bigint NOT NULL REFERENCES public.app_users(id) ON DELETE CASCADE,
  rating smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment text CHECK (comment IS NULL OR char_length(comment) BETWEEN 1 AND 500),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (restaurant_id, user_id)
);

CREATE INDEX IF NOT EXISTS restaurant_reviews_restaurant_idx
  ON public.restaurant_reviews (restaurant_id, updated_at DESC);

GRANT SELECT ON public.restaurant_reviews TO wswe_app;
GRANT INSERT (restaurant_id, user_id, rating, comment) ON public.restaurant_reviews TO wswe_app;
GRANT UPDATE (rating, comment, updated_at) ON public.restaurant_reviews TO wswe_app;
GRANT DELETE ON public.restaurant_reviews TO wswe_app;

COMMIT;
