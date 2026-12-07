"""Rules for voting on Manage Restaurant changes.

Every add, edit, delete or restore is only a proposal until VOTES_NEEDED
different logged-in users vote for it. This file has no SQL and no HTTP:
it describes a change in plain words and words the result for the user.
"""
from app.map.areas import AREA_CHOICES
from app.map.geo import distance

VOTES_NEEDED = 5
MAX_SUMMARY_LINES = 40
AREA_LABELS = dict(AREA_CHOICES)
ACTION_LABELS = {'add': 'Add', 'update': 'Edit', 'delete': 'Delete', 'restore': 'Restore'}


class NothingChangedError(ValueError):
    pass


def price_text(price):
    if price is None:
        return 'no price'
    number = float(price)
    return f"฿{int(number) if number.is_integer() else number:,}"


def dish_name(item):
    return item['dish'] + (f" ({item['variant']})" if item.get('variant') else '')


def display_name(name, branch_name=None):
    return f"{name} · {branch_name}" if branch_name else name


def _same(a, b):
    return (a or None) == (b or None)


def _same_price(a, b):
    if a is None or b is None:
        return a is None and b is None
    return float(a) == float(b)


def describe_change(action, data, current=None):
    """Short lines telling voters exactly what will happen if the change is approved."""
    if action == 'delete':
        return ['Hide this restaurant and its menu from the map (it can be restored later).']
    if action == 'restore':
        return ['Bring this deleted restaurant back with its saved menu.']
    if action == 'add':
        lines = [f"New restaurant: {display_name(data['name'], data.get('branch_name'))}",
                 f"Area: {AREA_LABELS.get(data['area_id'], data['area_id'])}",
                 f"Location: {data['latitude']:.5f}, {data['longitude']:.5f}",
                 f"{len(data['menu'])} dish{'es' if len(data['menu']) != 1 else ''} on the menu"]
        lines += [f"Dish: {dish_name(item)} · {price_text(item['price'])}" for item in data['menu']]
        return _limit(lines)

    lines = []
    if not _same(current.get('name'), data['name']):
        lines.append(f"Name: {current.get('name')} → {data['name']}")
    if not _same(current.get('branch_name'), data.get('branch_name')):
        lines.append(f"Branch: {current.get('branch_name') or 'none'} → {data.get('branch_name') or 'none'}")
    if not _same(current.get('parent_location_id'), data.get('parent_location_id')):
        lines.append('Parent location changed')
    if not _same(current.get('area_id'), data['area_id']):
        lines.append(f"Area: {AREA_LABELS.get(current.get('area_id'), current.get('area_id'))} → "
                     f"{AREA_LABELS.get(data['area_id'], data['area_id'])}")
    try:
        moved_m = distance((float(current['latitude']), float(current['longitude'])),
                           (data['latitude'], data['longitude'])) * 1000
    except (KeyError, TypeError, ValueError):
        moved_m = 0
    if moved_m >= 1:
        lines.append(f"Pin moved by about {moved_m:,.0f} m")

    old_menu = {item['id']: item for item in current.get('menu') or []}
    new_ids = set()
    for item in data['menu']:
        new_ids.add(item['id'])
        old = old_menu.get(item['id'])
        if old is None:
            lines.append(f"Add dish: {dish_name(item)} · {price_text(item['price'])}")
            continue
        if not _same_price(old.get('price'), item['price']):
            lines.append(f"{dish_name(old)}: price {price_text(old.get('price'))} → {price_text(item['price'])}")
        if not _same(old.get('dish'), item['dish']) or not _same(old.get('variant'), item.get('variant')):
            lines.append(f"Rename dish: {dish_name(old)} → {dish_name(item)}")
        details = [label for key, label in (('cuisine', 'cuisine'), ('category', 'dish type'),
                                            ('price_type', 'price type'), ('sales_channel', 'sales channel'))
                   if not _same(old.get(key), item.get(key)) and not (key == 'price_type' and item['price'] is None)]
        if details:
            lines.append(f"{dish_name(item)}: {', '.join(details)} changed")
    for menu_id, old in old_menu.items():
        if menu_id not in new_ids:
            lines.append(f"Remove dish: {dish_name(old)}")
    if not lines:
        raise NothingChangedError('Nothing changed, so there is nothing to vote on.')
    return _limit(lines)


def _limit(lines):
    if len(lines) <= MAX_SUMMARY_LINES:
        return lines
    hidden = len(lines) - (MAX_SUMMARY_LINES - 1)
    return lines[:MAX_SUMMARY_LINES - 1] + [f"…and {hidden} more changes"]


def result_message(result, action):
    """One sentence telling the user what happened to their change or vote."""
    state = result.get('state')
    votes = result.get('votes', 0)
    needed = result.get('needed', VOTES_NEEDED)
    if state == 'expired':
        return 'not used — 7-day duration limit reached'
    if state == 'removed':
        return 'Your vote was removed. No one else had voted, so the change was closed.'
    if action == 'withdraw':
        return f"Your vote was removed. The other votes stay: {votes} of {needed}."
    if state == 'applied':
        return f"{needed} people voted, so the change is now saved."
    if state == 'outdated':
        return ('Enough people voted, but the restaurant had already changed, so this change could not be used. '
                + (result.get('result') or ''))
    if result.get('already_voted'):
        return 'You already voted for this change. Each person can vote once.'
    if action == 'vote':
        return f"Thanks for voting! {votes} of {needed} votes so far."
    left = needed - votes
    return f"Sent for voting. It needs {left} more {'vote' if left == 1 else 'votes'} from other users before it happens."
