"""Validation for the mapped database editor; independent of HTTP and SQL."""
from decimal import Decimal, InvalidOperation
import math
from uuid import uuid4

from app.constants import CATEGORIES, CUISINES
from app.map.areas import AREA_IDS
from app.map.geo import CENTER, distance


class InvalidForm(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__(errors[0])


def validate(payload, action):
    if not isinstance(payload, dict):
        raise InvalidForm(['Restaurant data must be an object.'])
    errors = []
    result = {}

    def text(key, source=payload, required=False, limit=500):
        value = source.get(key, '')
        if value is None:
            value = ''
        if not isinstance(value, str) or '\x00' in value or len(value) > limit:
            errors.append(f'{key.replace("_", " ").capitalize()} must be text up to {limit} characters.')
            return ''
        value = value.strip()
        if required and not value:
            errors.append(f'{key.replace("_", " ").capitalize()} is required.')
        return value

    if action in ('update', 'delete', 'restore'):
        result['id'] = text('id', required=True)
        result['revision'] = text('revision', required=True)
    else:
        result['id'] = 'manual-' + uuid4().hex
    if action in ('delete', 'restore'):
        if errors:
            raise InvalidForm(errors)
        return result
    result['name'] = text('name', required=True)
    result['branch_name'] = text('branch_name') or None
    result['parent_location_id'] = text('parent_location_id') or None
    result['area_id'] = text('area_id', required=True)
    if result['area_id'] not in AREA_IDS:
        errors.append('Choose a supported area.')
    for field, bound in [('latitude', 90), ('longitude', 180)]:
        try:
            raw = payload.get(field)
            value = float(raw)
            if isinstance(raw, bool) or not math.isfinite(value) or not -bound <= value <= bound:
                raise ValueError()
            result[field] = value
        except (ValueError, TypeError, OverflowError):
            errors.append(f'Enter a valid {field}.')
    if all(k in result for k in ('latitude', 'longitude')):
        if distance(CENTER, (result['latitude'], result['longitude'])) > 10:
            errors.append('Restaurant location must be within 10 km of Mahidol Salaya.')
    menus = payload.get('menu')
    if not isinstance(menus, list) or len(menus) > 5000:
        errors.append('Menu must be a list of up to 5,000 items.')
        menus = []
    result['menu'] = []
    seen = set()
    for index, menu in enumerate(menus, 1):
        if not isinstance(menu, dict):
            errors.append(f'Dish {index} must be an object.')
            continue
        mid = text('id', menu)
        if mid and (mid in seen or action == 'add'):
            errors.append(f'Dish {index} has an invalid or repeated menu ID.')
        seen.add(mid)
        item = {'id': mid or 'manual-menu-' + uuid4().hex, 'is_new': not bool(mid),
                'dish': text('dish', menu, required=True), 'variant': text('variant', menu) or None,
                'cuisine': text('cuisine', menu), 'category': text('category', menu),
                'price_type': text('price_type', menu) or 'exact',
                'sales_channel': text('sales_channel', menu) or 'unknown'}
        if item['cuisine'] not in CUISINES or item['category'] not in CATEGORIES:
            errors.append(f'Dish {index}: choose a supported cuisine and dish type.')
        if item['price_type'] not in {'exact', 'starting_at', 'promotion', 'unknown'}:
            errors.append(f'Dish {index}: choose a supported price type.')
        if item['sales_channel'] not in {'unknown', 'dine_in', 'takeaway', 'delivery'}:
            errors.append(f'Dish {index}: choose a supported sales channel.')
        raw = menu.get('price')
        if raw is None or isinstance(raw, str) and not raw.strip():
            item['price'] = None
            item['price_type'] = 'unknown'
        else:
            try:
                price = Decimal(str(raw))
                if not price.is_finite() or price <= 0 or price != price.to_integral_value() or price > 1000000000:
                    raise ValueError()
                item['price'] = int(price)
                if item['price_type'] == 'unknown':
                    errors.append(f'Dish {index}: select a price type or leave the price blank.')
            except (ValueError, InvalidOperation):
                errors.append(f'Dish {index}: price must be a positive whole number, or blank if unknown.')
        result['menu'].append(item)
    if errors:
        raise InvalidForm(errors)
    return result
