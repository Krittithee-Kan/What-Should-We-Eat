CREATE TABLE IF NOT EXISTS public.app_sessions (
  token_hash text PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),
  user_id bigint NOT NULL REFERENCES public.app_users(id) ON DELETE CASCADE,
  expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS app_sessions_expiry_idx ON public.app_sessions(expires_at);

CREATE TABLE IF NOT EXISTS public.login_attempts (
  username text PRIMARY KEY,
  failures integer NOT NULL DEFAULT 0,
  locked_until timestamptz
);
REVOKE ALL ON public.app_sessions, public.login_attempts FROM PUBLIC;
