-- Manage Restaurant changes need votes: an add, edit, delete or restore waits
-- until enough different logged-in users vote for it, then it is applied with
-- audit.manage_restaurant. One user has one vote per change. Removing your vote
-- removes only your own vote row; other people's votes are never touched.
BEGIN;
CREATE TABLE IF NOT EXISTS public.restaurant_change_proposals (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  restaurant_id text NOT NULL,
  restaurant_name text NOT NULL,
  action text NOT NULL CHECK (action IN ('add', 'update', 'delete', 'restore')),
  payload jsonb NOT NULL,
  summary jsonb NOT NULL DEFAULT '[]'::jsonb,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'applied', 'outdated', 'expired')),
  result text,
  created_by bigint REFERENCES public.app_users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL DEFAULT (now() + interval '7 days'),
  closed_at timestamptz
);
ALTER TABLE public.restaurant_change_proposals
  ADD COLUMN IF NOT EXISTS expires_at timestamptz NOT NULL DEFAULT (now() + interval '7 days');
ALTER TABLE public.restaurant_change_proposals
  DROP CONSTRAINT IF EXISTS restaurant_change_proposals_status_check;
ALTER TABLE public.restaurant_change_proposals
  ADD CONSTRAINT restaurant_change_proposals_status_check
  CHECK (status IN ('pending', 'applied', 'outdated', 'expired'));
CREATE INDEX IF NOT EXISTS restaurant_change_proposals_status_idx
  ON public.restaurant_change_proposals (status, created_at);
CREATE INDEX IF NOT EXISTS restaurant_change_proposals_pending_restaurant_idx
  ON public.restaurant_change_proposals (restaurant_id) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS restaurant_change_proposals_pending_expiry_idx
  ON public.restaurant_change_proposals (expires_at) WHERE status = 'pending';

CREATE TABLE IF NOT EXISTS public.restaurant_change_votes (
  proposal_id bigint NOT NULL REFERENCES public.restaurant_change_proposals(id) ON DELETE CASCADE,
  user_id bigint NOT NULL REFERENCES public.app_users(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (proposal_id, user_id)  -- one vote per user per change
);

CREATE OR REPLACE FUNCTION public.expire_restaurant_changes()
RETURNS integer LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public AS $$
DECLARE
  expired_count integer;
BEGIN
  UPDATE public.restaurant_change_proposals
    SET status = 'expired', result = '7-day duration limit reached', closed_at = clock_timestamp()
    WHERE status = 'pending' AND expires_at <= clock_timestamp();
  GET DIAGNOSTICS expired_count = ROW_COUNT;
  RETURN expired_count;
END;
$$;

-- Adds one vote. When the change reaches the needed number of votes it is applied.
CREATE OR REPLACE FUNCTION public.restaurant_change_vote(change_id bigint, uid bigint, needed int)
RETURNS jsonb LANGUAGE plpgsql
SET search_path = pg_catalog, public, audit AS $$
DECLARE
  p public.restaurant_change_proposals%ROWTYPE;
  added int;
  votes int;
  outcome jsonb;
BEGIN
  SELECT * INTO p FROM public.restaurant_change_proposals WHERE id = change_id FOR UPDATE;
  IF NOT FOUND THEN
    RETURN jsonb_build_object('status', 404, 'error', 'That change no longer exists. Refresh the list.');
  END IF;
  IF p.status <> 'pending' THEN
    RETURN jsonb_build_object('change_id', p.id, 'state', p.status, 'needed', needed, 'already_voted', true,
      'votes', (SELECT count(*) FROM public.restaurant_change_votes WHERE proposal_id = p.id),
      'result', p.result);
  END IF;
  IF p.expires_at <= clock_timestamp() THEN
    UPDATE public.restaurant_change_proposals
      SET status = 'expired', result = '7-day duration limit reached', closed_at = clock_timestamp()
      WHERE id = p.id;
    RETURN jsonb_build_object('change_id', p.id, 'state', 'expired', 'needed', needed, 'already_voted', false,
      'votes', (SELECT count(*) FROM public.restaurant_change_votes WHERE proposal_id = p.id),
      'result', '7-day duration limit reached');
  END IF;
  INSERT INTO public.restaurant_change_votes (proposal_id, user_id) VALUES (p.id, uid) ON CONFLICT DO NOTHING;
  GET DIAGNOSTICS added = ROW_COUNT;
  SELECT count(*) INTO votes FROM public.restaurant_change_votes WHERE proposal_id = p.id;
  IF p.expires_at <= clock_timestamp() THEN
    IF added > 0 THEN
      DELETE FROM public.restaurant_change_votes WHERE proposal_id = p.id AND user_id = uid;
      SELECT count(*) INTO votes FROM public.restaurant_change_votes WHERE proposal_id = p.id;
    END IF;
    UPDATE public.restaurant_change_proposals
      SET status = 'expired', result = '7-day duration limit reached', closed_at = clock_timestamp()
      WHERE id = p.id;
    RETURN jsonb_build_object('change_id', p.id, 'state', 'expired', 'votes', votes,
      'needed', needed, 'already_voted', added = 0, 'result', '7-day duration limit reached');
  END IF;
  IF votes >= needed THEN
    -- The editor's own function applies it, including its check that the
    -- restaurant did not change after the change was proposed.
    outcome := audit.manage_restaurant(p.action, p.payload);
    IF outcome ? 'error' THEN
      p.status := 'outdated';
      p.result := outcome->>'error';
    ELSE
      p.status := 'applied';
    END IF;
    UPDATE public.restaurant_change_proposals SET status = p.status, result = p.result, closed_at = now()
      WHERE id = p.id;
  END IF;
  RETURN jsonb_build_object('change_id', p.id, 'state', p.status, 'votes', votes, 'needed', needed,
    'already_voted', added = 0, 'result', p.result);
END;
$$;

-- The only entry point the app uses: 'propose', 'vote' or 'withdraw'.
CREATE OR REPLACE FUNCTION public.restaurant_change_action(action text, payload jsonb)
RETURNS jsonb LANGUAGE plpgsql
SET search_path = pg_catalog, public, audit AS $$
DECLARE
  uid bigint := (payload->>'user_id')::bigint;
  needed int := (payload->>'needed')::int;
  rid text := payload->>'restaurant_id';
  change_action text := payload->>'change_action';
  target_id bigint := (payload->>'change_id')::bigint;
  current_record jsonb;
  new_id bigint;
  p public.restaurant_change_proposals%ROWTYPE;
  left_votes int;
BEGIN
  IF needed IS NULL OR needed < 2 OR needed > 50 THEN
    RETURN jsonb_build_object('status', 400, 'error', 'Invalid vote count.');
  END IF;
  IF uid IS NULL OR NOT EXISTS (SELECT 1 FROM public.app_users WHERE id = uid) THEN
    RETURN jsonb_build_object('status', 401, 'error', 'Please log in to manage restaurants.');
  END IF;

  PERFORM public.expire_restaurant_changes();

  IF action = 'vote' THEN
    RETURN public.restaurant_change_vote(target_id, uid, needed);
  END IF;

  IF action = 'withdraw' THEN
    SELECT * INTO p FROM public.restaurant_change_proposals
      WHERE id = target_id FOR UPDATE;
    IF NOT FOUND THEN
      RETURN jsonb_build_object('status', 404, 'error', 'That change no longer exists. Refresh the list.');
    END IF;
    IF p.status <> 'pending' THEN
      IF p.status = 'expired' THEN
        SELECT count(*) INTO left_votes FROM public.restaurant_change_votes WHERE proposal_id = p.id;
        RETURN jsonb_build_object('change_id', p.id, 'state', p.status, 'votes', left_votes,
          'needed', needed, 'result', p.result);
      END IF;
      RETURN jsonb_build_object('status', 409, 'error', 'Voting on this change has already finished.');
    END IF;
    -- Only this user's own vote is removed. Everyone else's votes stay as they are.
    DELETE FROM public.restaurant_change_votes WHERE proposal_id = p.id AND user_id = uid;
    SELECT count(*) INTO left_votes FROM public.restaurant_change_votes WHERE proposal_id = p.id;
    IF left_votes = 0 THEN
      -- Nobody supports it any more (no other votes exist), so the empty change is closed.
      DELETE FROM public.restaurant_change_proposals WHERE id = p.id;
    END IF;
    RETURN jsonb_build_object('change_id', p.id, 'state', CASE WHEN left_votes = 0 THEN 'removed' ELSE 'pending' END,
      'votes', left_votes, 'needed', needed);
  END IF;

  IF action <> 'propose' THEN
    RETURN jsonb_build_object('status', 400, 'error', 'Unknown change action.');
  END IF;
  IF change_action NOT IN ('add', 'update', 'delete', 'restore') THEN
    RETURN jsonb_build_object('status', 400, 'error', 'Unknown restaurant action.');
  END IF;
  IF change_action <> 'add' THEN
    -- Serialize proposals for the same restaurant so concurrent requests cannot
    -- both pass the pending-proposal check.
    PERFORM pg_advisory_xact_lock(hashtext(rid));
    IF EXISTS (SELECT 1 FROM public.restaurant_change_proposals
               WHERE restaurant_id = rid AND status = 'pending') THEN
      RETURN jsonb_build_object('status', 409,
        'error', 'There''s an ongoing vote for this restaurant. Resolve it first before making another proposal, or wait until the request expires.');
    END IF;
  END IF;
  IF (SELECT count(*) FROM public.restaurant_change_proposals WHERE created_by = uid AND status = 'pending') >= 20 THEN
    RETURN jsonb_build_object('status', 429, 'error', 'You have 20 changes waiting for votes. Wait until some finish.');
  END IF;
  IF change_action <> 'add' THEN
    current_record := audit.restaurant_snapshot(rid);
    IF current_record IS NULL THEN
      RETURN jsonb_build_object('status', 404, 'error', 'Restaurant no longer exists. Reload the list.');
    END IF;
    IF payload->'data'->>'revision' IS DISTINCT FROM md5(current_record::text) THEN
      RETURN jsonb_build_object('status', 409, 'error', 'This restaurant changed while you were editing. Reopen Edit to load the latest version.');
    END IF;
  END IF;
  INSERT INTO public.restaurant_change_proposals (restaurant_id, restaurant_name, action, payload, summary, created_by)
    VALUES (rid, payload->>'restaurant_name', change_action, payload->'data',
            coalesce(payload->'summary', '[]'::jsonb), uid)
    RETURNING id INTO new_id;
  RETURN public.restaurant_change_vote(new_id, uid, needed);
END;
$$;

REVOKE ALL ON FUNCTION public.restaurant_change_vote(bigint, bigint, int) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.restaurant_change_action(text, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.expire_restaurant_changes() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.expire_restaurant_changes() TO wswe_app;
COMMIT;
