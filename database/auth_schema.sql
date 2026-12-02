BEGIN;

CREATE TABLE IF NOT EXISTS public.app_users (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  username text NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9_]{3,20}$'),
  password_hash text NOT NULL CHECK (length(password_hash) BETWEEN 40 AND 300),
  created_at timestamptz NOT NULL DEFAULT now()
);

GRANT SELECT (id, username, password_hash, created_at) ON public.app_users TO wswe_app;
GRANT INSERT (username, password_hash) ON public.app_users TO wswe_app;

COMMIT;
