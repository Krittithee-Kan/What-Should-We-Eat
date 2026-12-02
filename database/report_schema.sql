-- Menu reports: logged-in users report a new dish or a new price.
-- Nothing on the menu changes until enough different people confirm the same report.
BEGIN;
CREATE TABLE IF NOT EXISTS public.menu_reports (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  restaurant_id text NOT NULL REFERENCES public.restaurants(id) ON DELETE CASCADE,
  kind text NOT NULL CHECK (kind IN ('price_change', 'new_dish')),
  menu_item_id text REFERENCES public.menu_items(id) ON DELETE CASCADE,
  dish text NOT NULL CHECK (char_length(btrim(dish)) BETWEEN 1 AND 120),
  variant text CHECK (variant IS NULL OR char_length(btrim(variant)) BETWEEN 1 AND 80),
  dish_type text REFERENCES public.dish_types(id),
  cuisine text REFERENCES public.cuisines(id),
  old_price numeric,
  new_price numeric NOT NULL CHECK (new_price > 0 AND new_price <= 100000 AND new_price = trunc(new_price)),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'applied', 'outdated')),
  created_by bigint REFERENCES public.app_users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  closed_at timestamptz,
  CHECK (kind = 'price_change' AND menu_item_id IS NOT NULL
      OR kind = 'new_dish' AND menu_item_id IS NULL AND dish_type IS NOT NULL AND cuisine IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS menu_reports_restaurant_idx ON public.menu_reports (restaurant_id, status);

CREATE TABLE IF NOT EXISTS public.menu_report_votes (
  report_id bigint NOT NULL REFERENCES public.menu_reports(id) ON DELETE CASCADE,
  user_id bigint NOT NULL REFERENCES public.app_users(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (report_id, user_id)
);

-- Adds one person's confirmation and changes the menu once enough people agree.
-- Internal: only called by public.menu_report_action below.
CREATE OR REPLACE FUNCTION public.menu_report_vote(rep_id bigint, uid bigint, needed int, joined boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, audit AS $$
DECLARE
  r public.menu_reports%ROWTYPE;
  added int;
  votes int;
  item record;
  before_record jsonb;
  after_record jsonb;
  new_item_id text;
BEGIN
  SELECT * INTO r FROM public.menu_reports WHERE id = rep_id FOR UPDATE;
  IF NOT FOUND THEN
    RETURN jsonb_build_object('code', 404, 'error', 'That report no longer exists. Refresh the page.');
  END IF;
  IF r.status <> 'pending' THEN
    RETURN jsonb_build_object('report_id', r.id, 'state', r.status, 'needed', needed, 'joined', joined,
      'already_confirmed', true,
      'confirmations', (SELECT count(*) FROM public.menu_report_votes WHERE report_id = r.id));
  END IF;
  INSERT INTO public.menu_report_votes (report_id, user_id) VALUES (r.id, uid) ON CONFLICT DO NOTHING;
  GET DIAGNOSTICS added = ROW_COUNT;
  SELECT count(*) INTO votes FROM public.menu_report_votes WHERE report_id = r.id;

  IF votes >= needed THEN
    -- Same lock as the restaurant editor, so both never change one menu at the same time.
    LOCK TABLE public.restaurants, public.menu_items,
      public.restaurant_area_assignments, audit.menu_evidence IN SHARE ROW EXCLUSIVE MODE;
    before_record := audit.restaurant_snapshot(r.restaurant_id);
    IF before_record IS NULL OR NOT (before_record->'restaurant'->>'active')::boolean THEN
      r.status := 'outdated';
    ELSIF r.kind = 'price_change' THEN
      SELECT * INTO item FROM public.menu_items WHERE id = r.menu_item_id AND active;
      IF NOT FOUND THEN
        r.status := 'outdated';
      ELSE
        UPDATE public.menu_items SET price_thb = r.new_price WHERE id = r.menu_item_id;
        INSERT INTO audit.menu_evidence (menu_item_id, record) VALUES (r.menu_item_id, jsonb_build_object(
          'price_type', 'exact', 'price_status', 'user_entered', 'price_scope', 'branch',
          'current_price_status', 'unknown',
          'community_report', jsonb_build_object('report_id', r.id, 'confirmations', votes, 'approved_at', now())))
          ON CONFLICT (menu_item_id) DO UPDATE SET record = audit.menu_evidence.record || EXCLUDED.record;
        r.status := 'applied';
      END IF;
    ELSE
      IF EXISTS (SELECT 1 FROM public.menu_items m WHERE m.restaurant_id = r.restaurant_id AND m.active
          AND lower(btrim(m.dish)) = lower(btrim(r.dish))
          AND coalesce(lower(btrim(m.variant)), '') = coalesce(lower(btrim(r.variant)), '')) THEN
        r.status := 'outdated';
      ELSE
        new_item_id := 'community-menu-' || r.id;
        INSERT INTO public.menu_items (id, restaurant_id, dish, variant, dish_type, cuisine, price_thb, dataset_key)
          VALUES (new_item_id, r.restaurant_id, r.dish, r.variant, r.dish_type, r.cuisine, r.new_price, 'manual');
        INSERT INTO audit.menu_evidence (menu_item_id, record) VALUES (new_item_id, jsonb_build_object(
          'price_type', 'exact', 'sales_channel', 'unknown', 'price_status', 'user_entered',
          'price_scope', 'branch', 'current_price_status', 'unknown', 'name_method', 'user_entered',
          'community_report', jsonb_build_object('report_id', r.id, 'confirmations', votes, 'approved_at', now())))
          ON CONFLICT (menu_item_id) DO UPDATE SET record = audit.menu_evidence.record || EXCLUDED.record;
        r.status := 'applied';
      END IF;
    END IF;
    IF r.status = 'applied' THEN
      after_record := audit.restaurant_snapshot(r.restaurant_id);
      INSERT INTO audit.restaurant_edits (restaurant_id, action, before_record, after_record)
        VALUES (r.restaurant_id, 'update', before_record, after_record);
    END IF;
    UPDATE public.menu_reports SET status = r.status, closed_at = now() WHERE id = r.id;
  END IF;

  RETURN jsonb_build_object('report_id', r.id, 'state', r.status, 'confirmations', votes,
    'needed', needed, 'joined', joined, 'already_confirmed', added = 0);
END;
$$;

-- The only way the web app changes reports: 'submit', 'confirm' or 'withdraw'.
CREATE OR REPLACE FUNCTION public.menu_report_action(action text, payload jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, audit AS $$
DECLARE
  uid bigint := (payload->>'user_id')::bigint;
  needed int := (payload->>'needed')::int;
  rid text := payload->>'restaurant_id';
  report_kind text := payload->>'kind';
  price numeric := (payload->>'price')::numeric;
  dish_name text := btrim(payload->>'dish');
  variant_name text := nullif(btrim(payload->>'variant'), '');
  item record;
  existing bigint;
  r public.menu_reports%ROWTYPE;
  left_votes int;
BEGIN
  IF needed IS NULL OR needed < 2 OR needed > 50 THEN
    RETURN jsonb_build_object('code', 400, 'error', 'Invalid confirmation count.');
  END IF;
  IF uid IS NULL OR NOT EXISTS (SELECT 1 FROM public.app_users WHERE id = uid) THEN
    RETURN jsonb_build_object('code', 401, 'error', 'Please log in to report menu changes.');
  END IF;

  IF action IN ('confirm', 'withdraw') THEN
    SELECT * INTO r FROM public.menu_reports WHERE id = (payload->>'report_id')::bigint FOR UPDATE;
    IF NOT FOUND THEN
      RETURN jsonb_build_object('code', 404, 'error', 'That report no longer exists. Refresh the page.');
    END IF;
    IF action = 'confirm' THEN
      RETURN public.menu_report_vote(r.id, uid, needed, false);
    END IF;
    IF r.status <> 'pending' THEN
      RETURN jsonb_build_object('code', 409, 'error', 'This report is already closed.');
    END IF;
    DELETE FROM public.menu_report_votes WHERE report_id = r.id AND user_id = uid;
    SELECT count(*) INTO left_votes FROM public.menu_report_votes WHERE report_id = r.id;
    IF left_votes = 0 THEN
      DELETE FROM public.menu_reports WHERE id = r.id;
    END IF;
    RETURN jsonb_build_object('report_id', r.id, 'state', CASE WHEN left_votes = 0 THEN 'removed' ELSE 'pending' END,
      'confirmations', left_votes, 'needed', needed);
  END IF;

  IF action <> 'submit' THEN
    RETURN jsonb_build_object('code', 400, 'error', 'Unknown report action.');
  END IF;
  IF report_kind NOT IN ('price_change', 'new_dish') THEN
    RETURN jsonb_build_object('code', 400, 'error', 'Choose what kind of change you are reporting.');
  END IF;
  IF price IS NULL OR price <= 0 OR price > 100000 OR price <> trunc(price) THEN
    RETURN jsonb_build_object('code', 400, 'error', 'Enter the price in whole baht, more than 0.');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM public.restaurants WHERE id = rid AND active) THEN
    RETURN jsonb_build_object('code', 404, 'error', 'That restaurant was not found.');
  END IF;
  -- One report at a time per restaurant, so two people never create the same report twice.
  PERFORM pg_advisory_xact_lock(hashtext('menu_reports:' || rid));

  IF report_kind = 'price_change' THEN
    SELECT * INTO item FROM public.menu_items
      WHERE id = payload->>'menu_item_id' AND restaurant_id = rid AND active;
    IF NOT FOUND THEN
      RETURN jsonb_build_object('code', 404, 'error', 'That dish is no longer on the menu. Refresh the page.');
    END IF;
    IF item.price_thb = price THEN
      RETURN jsonb_build_object('code', 409, 'error', 'The menu already shows this price.');
    END IF;
    SELECT id INTO existing FROM public.menu_reports
      WHERE status = 'pending' AND kind = 'price_change' AND menu_item_id = item.id AND new_price = price
      ORDER BY id LIMIT 1;
  ELSE
    IF dish_name IS NULL OR char_length(dish_name) NOT BETWEEN 1 AND 120 THEN
      RETURN jsonb_build_object('code', 400, 'error', 'Enter the dish name.');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM public.cuisines WHERE id = payload->>'cuisine')
        OR NOT EXISTS (SELECT 1 FROM public.dish_types WHERE id = payload->>'category') THEN
      RETURN jsonb_build_object('code', 400, 'error', 'Choose the food type and the kind of dish.');
    END IF;
    IF EXISTS (SELECT 1 FROM public.menu_items m WHERE m.restaurant_id = rid AND m.active
        AND lower(btrim(m.dish)) = lower(dish_name)
        AND coalesce(lower(btrim(m.variant)), '') = coalesce(lower(variant_name), '')) THEN
      RETURN jsonb_build_object('code', 409, 'error', 'This dish is already on the menu. Report a price change instead.');
    END IF;
    SELECT id INTO existing FROM public.menu_reports
      WHERE status = 'pending' AND kind = 'new_dish' AND restaurant_id = rid AND new_price = price
        AND lower(btrim(dish)) = lower(dish_name)
        AND coalesce(lower(btrim(variant)), '') = coalesce(lower(variant_name), '')
      ORDER BY id LIMIT 1;
  END IF;

  IF existing IS NOT NULL THEN
    -- Someone already reported exactly this, so this report counts as a confirmation.
    RETURN public.menu_report_vote(existing, uid, needed, true);
  END IF;
  IF (SELECT count(*) FROM public.menu_reports WHERE created_by = uid AND status = 'pending') >= 20 THEN
    RETURN jsonb_build_object('code', 429, 'error', 'You have 20 reports waiting. Wait until some are confirmed.');
  END IF;
  IF report_kind = 'price_change' THEN
    INSERT INTO public.menu_reports (restaurant_id, kind, menu_item_id, dish, variant, old_price, new_price, created_by)
      VALUES (rid, 'price_change', item.id, item.dish, item.variant, item.price_thb, price, uid)
      RETURNING id INTO existing;
  ELSE
    INSERT INTO public.menu_reports (restaurant_id, kind, dish, variant, dish_type, cuisine, new_price, created_by)
      VALUES (rid, 'new_dish', dish_name, variant_name, payload->>'category', payload->>'cuisine', price, uid)
      RETURNING id INTO existing;
  END IF;
  RETURN public.menu_report_vote(existing, uid, needed, false);
END;
$$;

REVOKE ALL ON FUNCTION public.menu_report_vote(bigint, bigint, int, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.menu_report_action(text, jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.menu_report_action(text, jsonb) TO wswe_app;
GRANT SELECT ON public.menu_reports, public.menu_report_votes TO wswe_app;
COMMIT;
