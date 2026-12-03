"""Map use cases: one filter pipeline for the list, markers and random choice."""
import math
import os
import random
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from app.logic.price_range import parse_price_range
from app.logic.filter import matching_dishes
from app.logic.pick import choose_restaurant
from app.logic.web import selection_response
from app.constants import CUISINES, CATEGORIES
from app.presentation import CUISINE_LABELS, CATEGORY_LABELS, build_dish_candidates
from app.data import postgres_catalog
from .catalog import Catalog
from .areas import AREA_CHOICES, AREA_IDS
from .geo import CENTER, RADIUS_KM, coordinate, distance

ROOT = Path(__file__).resolve().parents[2]


def open_status(row, now=None):
    if row['business_status'] in {'permanently_closed', 'closed', 'temporarily_closed'}:
        return False
    intervals = row.get('opening_intervals')
    if not isinstance(intervals, list):
        return None
    now = now or datetime.now(ZoneInfo('Asia/Bangkok'))
    # Structured weekly intervals only; free-text OSM hours are displayed, not guessed.
    try:
        parsed = []
        for item in intervals:
            day = item['day']
            if type(day) is not int or not 0 <= day <= 6:
                return None
            values = []
            for field in ('opens', 'closes'):
                h, m = map(int, item[field].split(':'))
                if not 0 <= h <= 24 or not 0 <= m < 60 or h == 24 and m != 0:
                    return None
                values.append(h * 60 + m)
            parsed.append((day, *values))
        minute = now.hour * 60 + now.minute
        for day, start, end in parsed:
            if end > start and now.weekday() == day and start <= minute < end:
                return True
            if end <= start and (now.weekday() == day and minute >= start or now.weekday() == (day + 1) % 7 and minute < end):
                return True
        return False
    except (KeyError, ValueError, TypeError, AttributeError):
        return None


def navigation(row, mode='walking'):
    if mode not in {'walking', 'bicycling', 'driving'}:
        raise ValueError('Invalid travel mode')
    return 'https://www.google.com/maps/dir/?' + urlencode({
        'api': 1, 'destination': f"{row['latitude']},{row['longitude']}", 'travelmode': mode})


def origin_from(payload):
    origin = payload.get('origin')
    if origin is None:
        return None
    return coordinate(origin['latitude'], origin['longitude'])


def chain_key(row):
    """Branches of one chain share a name (e.g. three Yoguruto shops); ignore capitals and extra spaces."""
    return ' '.join(str(row['name']).split()).casefold()


def nearest_branches(pairs, reference):
    """Keep only the closest branch of each chain that still has dishes to offer.

    pairs is a list of (restaurant row, matching dishes). Without this, a chain with
    many branches would be picked far more often, and often at a far-away branch.
    """
    best = {}
    for row, dishes in pairs:
        if not dishes:
            continue
        rank = (distance(reference, (row['latitude'], row['longitude'])), row['id'])
        key = chain_key(row)
        if key not in best or rank < best[key][0]:
            best[key] = (rank, row, dishes)
    return [(row, dishes) for _, row, dishes in sorted(best.values(), key=lambda value: value[0])]


def price_label(item):
    """How a dish's price is shown after a spin, including dishes with no exact price."""
    if item.get('price_thb') is not None:
        return f"฿{item['price_thb']:g}"
    listed = item.get('listed_price_thb')
    if listed is not None and item.get('price_type') == 'starting_at':
        return f"From ฿{listed:g}"
    if listed is not None and item.get('price_type') == 'promotion':
        return f"฿{listed:g} · Promotion"
    return 'Price not listed'


def unique_totals(rows):
    """Count each chain once, and each dish of a chain once even if many branches sell it."""
    chains, dishes = set(), set()
    for row in rows:
        key = chain_key(row)
        chains.add(key)
        for item in row.get('menu_items', []):
            dishes.add((key, ' '.join(str(item['name']).split()).casefold(),
                        ' '.join(str(item.get('variant') or '').split()).casefold()))
    return len(chains), len(dishes)


def public(row, reference=CENTER, detail=False):
    result = {k: v for k, v in row.items() if k not in {'menu_items', 'brand_menu_items', 'opening_intervals', 'alternative_names'}}
    result['distance_km'] = round(distance(reference, (row['latitude'], row['longitude'])), 3)
    result['open_now'] = open_status(row)
    result['menu_count'] = len(row['menu_items'])
    result['brand_menu_count'] = len(row.get('brand_menu_items', []))
    result['navigation_urls'] = {mode: navigation(row, mode) for mode in ('walking', 'bicycling', 'driving')}
    result['google_maps_url'] = 'https://www.google.com/maps/dir/?' + urlencode({'api': 1, 'destination': f"{row['latitude']},{row['longitude']}"})
    if detail:
        result['menu_items'] = row['menu_items']
        result['brand_menu_items'] = row.get('brand_menu_items', [])
    return result


class MapService:
    def __init__(self, catalog_path=None, roads_path=None):
        file_path = catalog_path or os.environ.get('MAP_DATA_PATH')
        if file_path:
            self.catalog = Catalog(file_path)
        else:
            self.catalog = Catalog(rows=postgres_catalog.load_rows())

    def bootstrap(self):
        from .areas import map_views
        rows = self.catalog.rows.values()
        unique_restaurants, unique_dishes = unique_totals(rows)
        return {'unique_restaurant_count': unique_restaurants, 'unique_menu_count': unique_dishes,'center': {'latitude': CENTER[0], 'longitude': CENTER[1]}, 'radius_km': RADIUS_KM,
                'area_choices': [{'value': key, 'label': label} for key, label in AREA_CHOICES],
                'area_views': map_views(),
                'count': len(self.catalog.rows), 'rejected_count': len(self.catalog.rejected),
                'menu_count': sum(len(r['menu_items']) for r in rows),
                'demo': any(r['is_demo'] for r in rows),
                'cuisine_choices': [{'value': c, 'label': CUISINE_LABELS[c]} for c in CUISINES],
                'dish_type_choices': [{'value': c, 'label': CATEGORY_LABELS[c]} for c in CATEGORIES],
                'spin_dish_count': sum(len(self._menu(r, {})) for r in rows if r['business_status'] not in {'closed', 'permanently_closed', 'temporarily_closed'}),
                'cuisines': sorted({str(c) for r in rows for c in r['cuisines']}),
                'categories': sorted({str(c) for r in rows for c in r['categories']}),
                'areas': sorted({r['area_name'] for r in rows if r['area_name']})}

    def filtered(self, payload):
        if not isinstance(payload, dict):
            raise ValueError('Filters must be an object')
        low, high = parse_price_range(payload)
        reference = origin_from(payload) or CENTER
        max_distance = payload.get('distance_km')
        if max_distance in ('', None):
            max_distance = None
        else:
            if isinstance(max_distance, bool):
                raise ValueError('Invalid distance')
            max_distance = float(max_distance)
            if not math.isfinite(max_distance) or not 0 < max_distance <= 10:
                raise ValueError('Distance must be between 0 and 10 km')
        selected_areas = payload.get('areas', [])
        if not isinstance(selected_areas, list) or any(not isinstance(key, str) or key not in AREA_IDS for key in selected_areas):
            raise ValueError('Choose supported areas')
        query = str(payload.get('search', '')).strip().casefold()
        matches = []
        for row in self.catalog.rows.values():
            if row['business_status'] in {'permanently_closed', 'closed', 'temporarily_closed'}:
                continue
            if payload.get('cuisine') and payload['cuisine'] not in row['cuisines']:
                continue
            if payload.get('category') and payload['category'] not in row['categories']:
                continue
            if selected_areas and not set(selected_areas).intersection(row['area_groups']):
                continue
            if payload.get('area') and payload['area'] != row['area_name']:
                continue
            if payload.get('campus') in {'inside', 'outside'} and row['inside_university'] is not (payload['campus'] == 'inside'):
                continue
            if payload.get('open_now') and open_status(row) is not True:
                continue
            if payload.get('vegetarian') and not row['vegetarian_available']:
                continue
            if payload.get('halal') and not row['halal_verified']:
                continue
            if max_distance and distance(reference, (row['latitude'], row['longitude'])) > max_distance:
                continue
            name_match = query in ' '.join([row['name'], row.get('name_en') or '', *row['alternative_names']]).casefold()
            eligible_menu = self._menu(row, payload)
            dish_filter = low is not None or high is not None or payload.get('cuisines') or payload.get('categories')
            if (dish_filter or query and not name_match) and not eligible_menu:
                continue
            item = public(row, reference)
            item['matching_dish_count'] = len(eligible_menu)
            matches.append(item)
        return sorted(matches, key=lambda r: (r['distance_km'], r['id']))

    def matches(self, payload):
        rows = self.filtered(payload)
        filters_active = (
            any(payload.get(key) is not None and payload.get(key) != '' for key in ('min_price', 'max_price', 'distance_km'))
            or any(bool(payload.get(key)) for key in ('cuisines', 'categories', 'areas', 'cuisine', 'category', 'area', 'open_now', 'vegetarian', 'halal'))
            or payload.get('campus') in {'inside', 'outside'}
            or bool(str(payload.get('search', '')).strip())
        )
        groups = {}
        for row in rows:
            groups.setdefault((row['longitude'], row['latitude']), []).append(row)
        features = []
        for i, (point, group) in enumerate(groups.items()):
            first = group[0]
            category = first['categories'][0] if first['categories'] else 'other'
            features.append({'type': 'Feature', 'id': i, 'geometry': {'type': 'Point', 'coordinates': list(point)},
                             'properties': {'id': first['id'], 'ids': json_ids(group),
                                            'name': first['name'] if len(group) == 1 else f'{len(group)} restaurants here',
                                            'category': category, 'group_count': len(group), 'highlighted': filters_active}})
        # Count what the wheel can land on: only the nearest branch of each chain.
        chains = set()
        dish_count = 0
        for row in rows:
            if row['matching_dish_count'] and chain_key(row) not in chains:
                chains.add(chain_key(row))
                dish_count += row['matching_dish_count']
        return {'restaurants': rows, 'restaurant_count': len({chain_key(row) for row in rows}),
                'filters_active': filters_active, 'dish_count': dish_count, 'geojson': {'type': 'FeatureCollection', 'features': features},
                'distance_reference': 'your location' if payload.get('origin') else 'Mahidol campus center'}

    def detail(self, rid, payload=None):
        if rid not in self.catalog.rows:
            raise ValueError('Restaurant not found')
        return public(self.catalog.rows[rid], origin_from(payload or {}) or CENTER, True)

    def pick(self, payload):
        # filtered() is sorted nearest first, so the first branch of each chain is the nearest.
        matches, chains = [], set()
        for row in self.filtered(payload):
            if chain_key(row) not in chains:
                chains.add(chain_key(row))
                matches.append(row)
        return {'restaurant': self.detail(random.choice(matches)['id'], payload) if matches else None}

    @staticmethod
    def _menu(row, payload):
        """Adapt local menus to the original per-dish matching contract."""
        low, high = parse_price_range(payload)
        cuisines, categories = payload.get('cuisines', []), payload.get('categories', [])
        if not isinstance(cuisines, list) or not isinstance(categories, list):
            raise ValueError('Cuisine and dish type selections must be arrays')
        query = str(payload.get('search', '')).strip().casefold()
        name_match = query in ' '.join([row['name'], row.get('name_en') or '', *row['alternative_names']]).casefold()
        # Dishes without an exact price can only join when no budget is set:
        # with a budget we cannot tell whether they fit.
        budget_set = low is not None or high is not None
        menu = [{'dish': m['name'] + (f" · {m['variant']}" if m.get('variant') else ''), 'price': m['price_thb'], 'cuisine': m['cuisine'],
                 'category': m['category'], 'menu_item_id': m['id'], 'is_demo': m['is_demo'], 'price_label': price_label(m)}
                for m in row['menu_items'] if (m['price_thb'] is not None or not budget_set)
                and (not query or name_match or query in m['name'].casefold())]
        return matching_dishes({'menu': menu}, {'min_price': low, 'max_price': high,
                                                'cuisines': cuisines, 'categories': categories})

    def _selection(self, candidates, number, helper, payload):
        result = selection_response(candidates, number, helper)
        if result['selected'] is None:
            return {**result, 'restaurant': None}
        chosen = candidates[result['selected']['index']]
        dish, row = chosen['dish'], chosen['restaurant']
        # Preserve source decimal prices; the original integer-price UI truncates them.
        result['selected'].update(restaurant_id=row['id'], menu_item_id=dish['menu_item_id'],
                                  price_thb=dish['price'], price_label=dish['price_label'], is_demo=dish['is_demo'],
                                  detail=f"{row['name']}  ·  {dish['price_label']}")
        result['restaurant'] = self.detail(row['id'], payload)
        return result

    def spin(self, payload):
        matches = [(self.catalog.rows[r['id']], self._menu(self.catalog.rows[r['id']], payload))
                   for r in self.filtered(payload)]
        matches = nearest_branches(matches, origin_from(payload) or CENTER)
        return self._selection(build_dish_candidates(matches), random.random(), 'Filtered menu matches', payload)

    def surprise(self, payload):
        # Same two-stage selection as the original: restaurant, then one dish.
        # Only local, in-scope, non-closed restaurants with known priced menus qualify.
        open_rows = [(r, self._menu(r, {})) for r in self.catalog.rows.values()
                     if r['business_status'] not in {'closed', 'permanently_closed', 'temporarily_closed'}]
        restaurants = [{**r, 'menu': dishes}
                       for r, dishes in nearest_branches(open_rows, origin_from(payload) or CENTER)]
        row, dishes = choose_restaurant(restaurants, {}, random.random())
        candidates = build_dish_candidates([(row, dishes)]) if row else []
        return self._selection(candidates, random.random(), 'A surprise from the full list',
                               {'origin': payload['origin']} if payload.get('origin') else {})



def json_ids(group):
    import json
    return json.dumps([r['id'] for r in group])


_service = None
_service_loaded_at = 0.0
_service_source = None
DATABASE_REFRESH_SECONDS = 2.0
_lock = threading.Lock()


def invalidate_catalog():
    global _service
    with _lock:
        _service = None


def service():
    global _service, _service_loaded_at, _service_source
    with _lock:
        database = not os.environ.get('MAP_DATA_PATH')
        source = ('postgres' if database else 'file', os.environ.get('MAP_DATA_PATH'))
        if (_service is None or source != _service_source
                or database and time.monotonic() - _service_loaded_at >= DATABASE_REFRESH_SECONDS):
            _service = MapService()
            _service_loaded_at = time.monotonic()
            _service_source = source
        return _service
