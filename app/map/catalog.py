"""Validated local JSON/SQLite catalog. Invalid rows are reported, never plotted."""
import csv
import json
import math
import sqlite3
from pathlib import Path
from .geo import CENTER, RADIUS_KM, coordinate, distance
from .areas import groups_for


def array(value):
    if value is None:
        return []
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return parsed
        except ValueError:
            pass
        return [value]
    return value if isinstance(value, list) else []


def price(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def read_rows(path):
    """Accept the collection agent's release folder without importing review rows."""
    if path.is_dir():
        path = path / 'restaurants.json'
    sources, menus = {}, {}
    if path.suffix.lower() in {'.sqlite', '.db', '.sqlite3'}:
        with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
            db.row_factory = sqlite3.Row
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
            table = 'map_restaurants' if 'map_restaurants' in tables else 'restaurants'
            rows = [dict(r) for r in db.execute('SELECT * FROM ' + table)]
            menu_table = 'ready_menu_items' if 'ready_menu_items' in tables else 'menu_items'
            if menu_table in tables:
                for row in db.execute('SELECT * FROM ' + menu_table):
                    m = dict(row)
                    menus.setdefault(str(m['restaurant_id']), []).append(m)
            if 'sources' in tables:
                sources = {r['source_id']: r['source_url'] for r in db.execute('SELECT source_id, source_url FROM sources')}
            for r in rows:
                for key in ('inside_university', 'vegetarian_available', 'is_demo'):
                    if r.get(key) in (0, 1):
                        r[key] = bool(r[key])
    else:
        raw = json.loads(path.read_text(encoding='utf-8'))
        rows = raw.get('restaurants', []) if isinstance(raw, dict) else raw
        sibling = path.parent / 'menu_items.json'
        if sibling.exists():
            for m in json.loads(sibling.read_text(encoding='utf-8')):
                menus.setdefault(str(m.get('restaurant_id')), []).append(m)
        source_file = path.parent / 'sources.csv'
        if source_file.exists():
            with source_file.open(encoding='utf-8-sig', newline='') as file:
                sources = {r['source_id']: r.get('source_url') for r in csv.DictReader(file)}
    if not isinstance(rows, list):
        raise ValueError('Catalog must contain a restaurant array')
    for r in rows:
        if not isinstance(r, dict):
            continue
        rid = str(r.get('restaurant_id', r.get('id')))
        if rid in menus:
            r['menu_items'] = menus[rid]
        if not r.get('source_urls'):
            r['source_urls'] = [sources[sid] for sid in array(r.get('source_ids')) if sources.get(sid)]
    return rows


class Catalog:
    def __init__(self, path=None, *, rows=None):
        self.rows = {}
        self.rejected = []
        raw = read_rows(Path(path)) if rows is None else rows
        if not isinstance(raw, list):
            raise ValueError('Catalog must contain a restaurant array')
        for index, r in enumerate(raw):
            try:
                normalized = self.normalize(r)
                rid = normalized['id']
                if rid in self.rows:
                    raise ValueError('Duplicate restaurant ID')
                self.rows[rid] = normalized
            except (ValueError, TypeError, KeyError, AttributeError) as error:
                self.rejected.append({'row': index, 'reason': str(error)})

    @staticmethod
    def normalize(r):
        rid = r.get('restaurant_id', r.get('id'))
        if r.get('release_set') not in (None, 'map', 'ready'):
            raise ValueError('Record is awaiting review')
        name = r.get('name_th') or r.get('display_name') or r.get('name_en') or r.get('name') or r.get('name_original')
        if not isinstance(rid, str) or not rid or not isinstance(name, str) or not name.strip():
            raise ValueError('Stable string ID and name are required')
        point = coordinate(r.get('latitude'), r.get('longitude'))
        if distance(CENTER, point) > RADIUS_KM:
            raise ValueError('Outside the 10 km campus boundary')
        menus = []
        raw_menus = r.get('menu_items', r.get('menu', [])) or []
        if isinstance(raw_menus, str):
            raw_menus = json.loads(raw_menus)
        for i, m in enumerate(raw_menus):
            if m.get('release_set') not in (None, 'ready') or m.get('price_scope') == 'brand':
                continue
            title = m.get('name_th') or m.get('display_name') or m.get('name_en') or m.get('name') or m.get('dish')
            if not isinstance(title, str) or not title:
                continue
            menus.append({'id': str(m.get('menu_item_id', m.get('id', f'{rid}:menu:{i}'))),
                          'name': title, 'price_thb': price(m.get('price_thb', m.get('price'))) if m.get('price_type', 'exact') == 'exact' else None,
                          'listed_price_thb': price(m.get('price_thb', m.get('price'))),
                          'category': m.get('category'), 'cuisine': m.get('cuisine'),
                          'variant': m.get('variant'), 'price_status': m.get('price_status'),
                          'current_price_status': m.get('current_price_status'),
                          'checked_at': m.get('checked_at'), 'source_id': m.get('source_id'),
                          'source_url': m.get('source_url'), 'verification_status': m.get('verification_status'),
                          'price_type': m.get('price_type', 'exact'), 'sales_channel': m.get('sales_channel', 'unknown'),
                          'is_demo': m.get('is_demo') is True or r.get('is_demo') is True})
        prices = [m['price_thb'] for m in menus if m['price_thb'] is not None]
        brand_menus = [dict(id=m['id'], name=m['dish'], variant=m.get('variant'),
                            category=m['dish_type'], cuisine=m['cuisine'],
                            price_thb=price(m.get('price_thb')), price_type=m['price_type'],
                            price_scope='brand', price_status=m['price_status'],
                            sales_channel=m['sales_channel'], checked_at=m.get('checked_at'))
                       for m in r.get('brand_menu', [])]
        categories = array(r.get('restaurant_categories', r.get('restaurant_category')))
        cuisines = array(r.get('cuisine_types'))
        for values in (categories, cuisines, array(r.get('alternative_names')), array(r.get('source_urls'))):
            if any(not isinstance(value, str) for value in values):
                raise ValueError('Categories, cuisines, names and source URLs must be string arrays')
        intervals = r.get('opening_intervals', r.get('opening_hours_structured'))
        if isinstance(intervals, str):
            intervals = json.loads(intervals)
        area_groups, area_group_source = groups_for(r, categories)
        return {
            'area_groups': area_groups, 'area_group_source': area_group_source,
            'id': rid, 'name': name, 'name_en': r.get('name_en'),
            'alternative_names': array(r.get('alternative_names')),
            'latitude': point[0], 'longitude': point[1],
            'categories': categories, 'cuisines': cuisines,
            'area_name': r.get('area_name'), 'address': r.get('full_address'),
            'inside_university': r.get('inside_university') if type(r.get('inside_university')) is bool else None,
            'location_accuracy': r.get('location_accuracy') or 'unknown',
            'verification_status': r.get('location_verification_status') or r.get('verification_status') or 'unknown',
            'business_status': r.get('business_status'),
            'opening_hours': r.get('opening_hours_raw', r.get('opening_hours')),
            'opening_intervals': intervals,
            'vegetarian_available': r.get('vegetarian_available') if type(r.get('vegetarian_available')) is bool else None,
            'halal_verified': True if r.get('halal_status') == 'verified' else None,
            'source_urls': array(r.get('source_urls')), 'menu_items': menus,
            'brand_menu_items': brand_menus,
            'price_min': min(prices) if prices else None, 'price_max': max(prices) if prices else None,
            'is_demo': r.get('is_demo') is True,
            'parent_location_id': r.get('parent_location_id'),
            'parent_location': r.get('parent_location'),
            'branch_name': r.get('branch_name'),
            'distance_from_university_km': distance(CENTER, point),
            'building_name': r.get('building_name'), 'floor': r.get('floor'),
            'image_url': r.get('image_url'),
        }
