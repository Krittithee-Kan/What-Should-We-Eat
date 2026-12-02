BEGIN;
CREATE TABLE IF NOT EXISTS audit.restaurant_edits (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  edited_at timestamptz NOT NULL DEFAULT now(),
  restaurant_id text NOT NULL REFERENCES public.restaurants(id),
  action text NOT NULL CHECK (action IN ('add','update','delete','restore')),
  before_record jsonb,
  after_record jsonb NOT NULL
);
ALTER TABLE audit.restaurant_edits DROP CONSTRAINT IF EXISTS restaurant_edits_action_check;
ALTER TABLE audit.restaurant_edits ADD CONSTRAINT restaurant_edits_action_check
  CHECK (action IN ('add','update','delete','restore'));

CREATE OR REPLACE FUNCTION audit.restaurant_snapshot(rid text)
RETURNS jsonb LANGUAGE sql STABLE AS $$
  SELECT jsonb_build_object('restaurant',to_jsonb(r),
    'area',(SELECT to_jsonb(a) FROM public.restaurant_area_assignments a WHERE a.restaurant_id=r.id),
    'menus',coalesce((SELECT jsonb_agg(to_jsonb(m) || jsonb_build_object('evidence',e.record) ORDER BY m.id)
      FROM public.menu_items m LEFT JOIN audit.menu_evidence e ON e.menu_item_id=m.id
      WHERE m.restaurant_id=r.id AND m.active),'[]'::jsonb))
  FROM public.restaurants r WHERE r.id=rid;
$$;

CREATE OR REPLACE FUNCTION audit.manage_restaurant(operation text, payload jsonb)
RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
  rid text := payload->>'id';
  previous jsonb;
  current_record jsonb;
  item jsonb;
  old_item record;
  area_record jsonb;
  new_price numeric;
BEGIN
  IF operation NOT IN ('detail','add','update','delete','restore') THEN
    RETURN jsonb_build_object('status',400,'error','Unknown restaurant action.');
  END IF;
  IF operation <> 'detail' THEN
    -- Serialize with imports as well as other editors. Readers remain unblocked.
    LOCK TABLE public.restaurants, public.menu_items,
      public.restaurant_area_assignments, audit.menu_evidence IN SHARE ROW EXCLUSIVE MODE;
  END IF;
  previous := audit.restaurant_snapshot(rid);
  IF operation <> 'add' AND (previous IS NULL OR operation <> 'restore' AND NOT (previous->'restaurant'->>'active')::boolean) THEN
    RETURN jsonb_build_object('status',404,'error','Restaurant no longer exists. Reload the list.');
  END IF;
  IF operation = 'restore' AND ((previous->'restaurant'->>'active')::boolean OR NOT EXISTS (
      SELECT 1 FROM audit.restaurant_edits WHERE restaurant_id=rid AND action='delete')) THEN
    RETURN jsonb_build_object('status',409,'error','This restaurant is not in the deleted list. Refresh the list.');
  END IF;
  IF operation = 'detail' THEN
    RETURN jsonb_build_object('id',rid,'name',previous->'restaurant'->>'name',
      'branch_name',previous->'restaurant'->'branch_name',
      'parent_location_id',previous->'restaurant'->'parent_location_id',
      'latitude',previous->'restaurant'->'latitude',
      'longitude',previous->'restaurant'->'longitude',
      'area_id',coalesce(previous->'area'->>'area_id','other'),
      'revision',md5(previous::text),
      'menu',coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id',m->>'id','dish',m->>'dish','variant',m->'variant',
        'category',m->>'dish_type','cuisine',m->>'cuisine','price',m->'price_thb',
        'price_type',CASE WHEN m->>'price_thb' IS NULL THEN 'unknown'
          ELSE coalesce(m->'evidence'->>'price_type','exact') END,
        'sales_channel',coalesce(m->'evidence'->>'sales_channel','unknown')) ORDER BY m->>'id')
        FROM jsonb_array_elements(previous->'menus') m),'[]'::jsonb));
  END IF;
  IF operation IN ('update','delete','restore') AND payload->>'revision' IS DISTINCT FROM md5(previous::text) THEN
    RETURN jsonb_build_object('status',409,'error','This restaurant changed while you were editing. Reopen Edit to load the latest version.');
  END IF;
  IF operation = 'add' AND previous IS NOT NULL THEN
    RETURN jsonb_build_object('status',409,'error','Restaurant ID already exists. Please try again.');
  END IF;
  IF operation IN ('add','update') THEN
    IF payload->>'parent_location_id' IS NOT NULL AND NOT EXISTS (
      SELECT 1 FROM public.parent_locations WHERE id=payload->>'parent_location_id') THEN
      RETURN jsonb_build_object('status',400,'error','Choose an existing parent location.');
    END IF;
    FOR item IN SELECT * FROM jsonb_array_elements(payload->'menu') LOOP
      IF NOT (item->>'is_new')::boolean AND NOT EXISTS (
        SELECT 1 FROM public.menu_items WHERE id=item->>'id' AND restaurant_id=rid AND active) THEN
        RETURN jsonb_build_object('status',400,'error','A menu item does not belong to this restaurant. Reload Edit.');
      ELSIF (item->>'is_new')::boolean AND EXISTS (SELECT 1 FROM public.menu_items WHERE id=item->>'id') THEN
        RETURN jsonb_build_object('status',409,'error','Menu ID already exists. Please try again.');
      END IF;
    END LOOP;
  END IF;

  IF operation IN ('delete','restore') THEN
    UPDATE public.restaurants SET active=(operation='restore') WHERE id=rid;
  ELSE
    IF operation = 'add' THEN
      INSERT INTO public.restaurants(id,name,branch_name,parent_location_id,latitude,longitude,location_accuracy,dataset_key)
      VALUES(rid,payload->>'name',payload->>'branch_name',payload->>'parent_location_id',
        (payload->>'latitude')::double precision,(payload->>'longitude')::double precision,'user_provided','manual');
    ELSE
      UPDATE public.restaurants SET name=payload->>'name',branch_name=payload->>'branch_name',
        parent_location_id=payload->>'parent_location_id',
        location_accuracy=CASE WHEN latitude IS DISTINCT FROM (payload->>'latitude')::double precision
          OR longitude IS DISTINCT FROM (payload->>'longitude')::double precision THEN 'user_provided' ELSE location_accuracy END,
        latitude=(payload->>'latitude')::double precision,longitude=(payload->>'longitude')::double precision
      WHERE id=rid;
    END IF;
    IF previous->'area'->>'area_id' IS DISTINCT FROM payload->>'area_id' THEN
      area_record := jsonb_build_object('method','user_entered','updated_at',now());
      INSERT INTO public.restaurant_area_assignments(restaurant_id,area_id,record)
        VALUES(rid,payload->>'area_id',area_record)
        ON CONFLICT(restaurant_id) DO UPDATE SET area_id=EXCLUDED.area_id,record=EXCLUDED.record;
    END IF;
    UPDATE public.menu_items SET active=false WHERE restaurant_id=rid AND active
      AND id NOT IN (SELECT m->>'id' FROM jsonb_array_elements(payload->'menu') m);
    FOR item IN SELECT * FROM jsonb_array_elements(payload->'menu') LOOP
      new_price := (item->>'price')::numeric;
      SELECT m.*,e.record AS evidence INTO old_item FROM public.menu_items m
        LEFT JOIN audit.menu_evidence e ON e.menu_item_id=m.id WHERE m.id=item->>'id';
      IF FOUND AND ROW(old_item.dish,old_item.variant,old_item.dish_type,old_item.cuisine,old_item.price_thb,
        CASE WHEN old_item.price_thb IS NULL THEN 'unknown' ELSE coalesce(old_item.evidence->>'price_type','exact') END,
        coalesce(old_item.evidence->>'sales_channel','unknown')) IS NOT DISTINCT FROM
        ROW(item->>'dish',item->>'variant',item->>'category',item->>'cuisine',new_price,
            item->>'price_type',item->>'sales_channel') THEN
        CONTINUE;
      END IF;
      INSERT INTO public.menu_items(id,restaurant_id,dish,variant,dish_type,cuisine,price_thb,dataset_key)
        VALUES(item->>'id',rid,item->>'dish',item->>'variant',item->>'category',item->>'cuisine',new_price,'manual')
        ON CONFLICT(id) DO UPDATE SET dish=EXCLUDED.dish,variant=EXCLUDED.variant,
          dish_type=EXCLUDED.dish_type,cuisine=EXCLUDED.cuisine,price_thb=EXCLUDED.price_thb;
      INSERT INTO audit.menu_evidence(menu_item_id,record) VALUES(item->>'id',jsonb_build_object(
        'price_type',item->>'price_type','sales_channel',item->>'sales_channel',
        'price_status',CASE WHEN new_price IS NULL THEN 'unpriced' ELSE 'user_entered' END,
        'price_scope','branch','current_price_status','unknown','name_method','user_entered',
        'user_edit',jsonb_build_object('updated_at',now())))
        ON CONFLICT(menu_item_id) DO UPDATE SET record=audit.menu_evidence.record || EXCLUDED.record;
    END LOOP;
  END IF;
  current_record := audit.restaurant_snapshot(rid);
  IF previous IS DISTINCT FROM current_record THEN
    INSERT INTO audit.restaurant_edits(restaurant_id,action,before_record,after_record)
      VALUES(rid,operation,previous,current_record);
  END IF;
  RETURN jsonb_build_object('id',rid,'name',current_record->'restaurant'->>'name','action',operation);
END;
$$;
REVOKE ALL ON FUNCTION audit.restaurant_snapshot(text), audit.manage_restaurant(text,jsonb) FROM PUBLIC;
COMMIT;
