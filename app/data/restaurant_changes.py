"""Store Manage Restaurant changes and votes in PostgreSQL.

The database function public.restaurant_change_action counts the votes and
applies a change with audit.manage_restaurant once enough users agree.
Values reach SQL only as hex-encoded JSON (see restaurant_admin.json_sql).
"""
from app.data.restaurant_admin import ConflictError, detail, json_sql, query
from app.auth.voters import require_voter
from app.logic.manage import validate
from app.logic.restaurant_changes import (ACTION_LABELS, VOTES_NEEDED, describe_change,
                                          display_name, result_message)


def _restaurant_name(restaurant_id):
    row = query("SELECT coalesce((SELECT jsonb_build_object('name', name, 'branch_name', branch_name) "
                f"FROM public.restaurants WHERE id = {json_sql({'id': restaurant_id})}->>'id'), '{{}}'::jsonb);")
    if not row:
        raise ValueError('Restaurant no longer exists. Reload the list.')
    return display_name(row['name'], row.get('branch_name'))


def _finish(result, action):
    if result.get('state') == 'applied':
        from app.map.service import invalidate_catalog
        invalidate_catalog()
    return {'change': result, 'applied': result.get('state') == 'applied',
            'message': result_message(result, action)}


def propose(action, payload, user):
    """Turn a Manage Restaurant save, delete or restore into a change that waits for votes."""
    require_voter(user)
    if action not in ACTION_LABELS:
        raise ValueError('Unknown restaurant action.')
    data = validate(payload, action)
    if action == 'update':
        current = detail(data['id'])
        if data['revision'] != current['revision']:
            raise ConflictError('This restaurant changed while you were editing. Reopen Edit to load the latest version.')
        name = display_name(data['name'], data.get('branch_name'))
    elif action == 'add':
        current = None
        name = display_name(data['name'], data.get('branch_name'))
    else:
        current = None
        name = _restaurant_name(data['id'])
    summary = describe_change(action, data, current)
    result = query("SELECT public.restaurant_change_action('propose', " + json_sql({
        'user_id': user['id'], 'needed': VOTES_NEEDED, 'change_action': action,
        'restaurant_id': data['id'], 'restaurant_name': name, 'data': data, 'summary': summary}) + ");")
    return _finish(result, 'propose')


def vote(change_id, user):
    require_voter(user)
    return _finish(query("SELECT public.restaurant_change_action('vote', " + json_sql({
        'user_id': user['id'], 'needed': VOTES_NEEDED, 'change_id': _change_id(change_id)}) + ");"), 'vote')


def withdraw(change_id, user):
    require_voter(user)
    return _finish(query("SELECT public.restaurant_change_action('withdraw', " + json_sql({
        'user_id': user['id'], 'needed': VOTES_NEEDED, 'change_id': _change_id(change_id)}) + ");"), 'withdraw')


def expire():
    """Expire proposals whose seven-day deadline has passed."""
    return query("SELECT public.expire_restaurant_changes();")


def _change_id(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError('A change is required.')
    return value


def pending(user):
    """Changes waiting for votes, plus the last few that finished, for the Manage dialog."""
    require_voter(user)
    expire()
    parameter = json_sql({'user_id': user['id']})
    result = query(f"""WITH me AS (SELECT ({parameter}->>'user_id')::bigint AS uid),
    rows AS (
      SELECT p.*, (SELECT count(*) FROM public.restaurant_change_votes v WHERE v.proposal_id = p.id) AS votes,
             EXISTS (SELECT 1 FROM public.restaurant_change_votes v, me
                     WHERE v.proposal_id = p.id AND v.user_id = me.uid) AS voted
      FROM public.restaurant_change_proposals p)
    SELECT jsonb_build_object(
      'pending', coalesce((SELECT jsonb_agg(jsonb_build_object(
          'id', id, 'restaurant_id', restaurant_id, 'restaurant_name', restaurant_name, 'action', action,
          'summary', summary, 'votes', votes, 'voted', voted, 'created_at', created_at,
          'expires_at', expires_at)
          ORDER BY created_at) FROM rows WHERE status = 'pending'), '[]'::jsonb),
      'recent', coalesce((SELECT jsonb_agg(x ORDER BY x->>'closed_at' DESC) FROM (
          SELECT jsonb_build_object('id', id, 'restaurant_name', restaurant_name, 'action', action,
            'status', status, 'result', result, 'closed_at', closed_at) AS x
          FROM rows WHERE status <> 'pending' AND closed_at > now() - interval '3 days'
          ORDER BY closed_at DESC LIMIT 5) recent), '[]'::jsonb),
      'server_now', clock_timestamp());""")
    result['needed'] = VOTES_NEEDED
    for change in result['pending']:
        change['action_label'] = ACTION_LABELS[change['action']]
    for change in result['recent']:
        change['action_label'] = ACTION_LABELS[change['action']]
    return result
