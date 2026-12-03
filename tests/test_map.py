"""Map acceptance: real input validation, shared filters and road legality."""
import gzip
import json
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from app.map.catalog import Catalog
from app.map.geo import CENTER, coordinate
from app.map.routing import Router, allowed
from app.map.service import MapService, open_status


def restaurant(rid='a', **values):
    return {'restaurant_id': rid, 'display_name': 'ร้านทดสอบ', 'latitude': CENTER[0],
            'longitude': CENTER[1], 'restaurant_categories': ['noodles'], 'cuisine_types': ['thai'],
            'inside_university': True, 'menu_items': [
                {'menu_item_id': rid + '-1', 'display_name': 'Noodles', 'price_thb': 60},
                {'menu_item_id': rid + '-2', 'display_name': 'Tea', 'price_thb': 20}], **values}


def catalog(tmp_path, rows):
    path = tmp_path / 'restaurants.json'
    path.write_text(json.dumps(rows))
    return path


@pytest.mark.parametrize('point', [(100.32, 13.79), (float('nan'), 100), (True, 100), ('13.7', 100), (91, 0), (0, 181)])
def test_invalid_and_reversed_coordinates(point):
    with pytest.raises(ValueError):
        coordinate(*point)


def test_catalog_rejects_duplicates_review_and_outside_scope(tmp_path):
    c = Catalog(catalog(tmp_path, [restaurant(), restaurant(), restaurant('outside', latitude=14),
                                 restaurant('pending', release_set='review'), restaurant('missing', latitude=None)]))
    assert list(c.rows) == ['a']
    assert len(c.rejected) == 4


def test_new_release_json_joins_only_ready_branch_menus(tmp_path):
    path = catalog(tmp_path, [restaurant(menu_items=[])])
    (tmp_path/'menu_items.json').write_text(json.dumps([
        {'restaurant_id': 'a', 'display_name': 'Ready', 'price_thb': 10, 'release_set': 'ready', 'price_scope': 'branch'},
        {'restaurant_id': 'a', 'display_name': 'Pending', 'price_thb': 20, 'release_set': 'review'},
        {'restaurant_id': 'a', 'display_name': 'Brand', 'price_thb': 30, 'release_set': 'ready', 'price_scope': 'brand'}]))
    c = Catalog(path)
    assert [m['name'] for m in c.rows['a']['menu_items']] == ['Ready']


def test_sqlite_reads_release_views_and_sources(tmp_path):
    path = tmp_path/'catalog.sqlite'
    with sqlite3.connect(path) as db:
        db.executescript('''CREATE TABLE restaurants(restaurant_id TEXT, display_name TEXT,
          latitude REAL, longitude REAL, inside_university INTEGER, release_set TEXT, source_ids TEXT);
          CREATE VIEW map_restaurants AS SELECT * FROM restaurants WHERE release_set='map';
          CREATE TABLE menu_items(restaurant_id TEXT, display_name TEXT, price_thb REAL, release_set TEXT);
          CREATE VIEW ready_menu_items AS SELECT * FROM menu_items WHERE release_set='ready';
          CREATE TABLE sources(source_id TEXT, source_url TEXT);''')
        db.execute('INSERT INTO restaurants VALUES(?,?,?,?,?,?,?)',('a','Actual',*CENTER,1,'map','["s"]'))
        db.execute('INSERT INTO restaurants VALUES(?,?,?,?,?,?,?)',('b','Pending',*CENTER,0,'review',None))
        db.execute("INSERT INTO menu_items VALUES('a','Ready',50,'ready')")
        db.execute("INSERT INTO menu_items VALUES('a','Unverified',99,'review')")
        db.execute("INSERT INTO sources VALUES('s','https://example.org/evidence')")
    c = Catalog(path)
    assert list(c.rows) == ['a']
    assert c.rows['a']['inside_university'] is True
    assert c.rows['a']['source_urls'] == ['https://example.org/evidence']
    assert len(c.rows['a']['menu_items']) == 1


def test_unknown_prices_not_zero_and_raw_hours_not_open_now(tmp_path):
    s = MapService(catalog(tmp_path,[restaurant(menu_items=[{'display_name':'Unknown','price_thb':None}],opening_hours_raw='24/7')]))
    r = s.detail('a')
    assert r['price_min'] is None and r['open_now'] is None
    assert s.filtered({'max_price':100}) == []
    assert s.filtered({'open_now':True}) == []


def test_all_filters_random_and_geojson_use_same_matches(tmp_path):
    rows = [restaurant(), restaurant('b', inside_university=False, cuisine_types=['japanese']),
            restaurant('closed',business_status='permanently_closed')]
    s = MapService(catalog(tmp_path, rows))
    filters = {'search':'Noodles','min_price':40,'max_price':80,'cuisine':'thai','category':'noodles',
               'campus':'inside','distance_km':.5}
    result = s.matches(filters)
    assert [r['id'] for r in result['restaurants']] == ['a']
    assert result['geojson']['features'][0]['geometry']['coordinates'] == [CENTER[1],CENTER[0]]
    assert {s.pick(filters)['restaurant']['id'] for _ in range(10)} == {'a'}
    # Tea's price cannot satisfy a search for the more expensive noodles.
    assert s.filtered({'search':'Noodles','max_price':30}) == []
    assert s.pick({'search':'nonexistent'}) == {'restaurant':None}


def test_colocated_stalls_remain_separate_but_grouped(tmp_path):
    s = MapService(catalog(tmp_path,[restaurant('a'),restaurant('b')]))
    data = s.matches({})
    assert len(data['restaurants']) == 2
    assert len(data['geojson']['features']) == 1
    assert json.loads(data['geojson']['features'][0]['properties']['ids']) == ['a','b']


@pytest.mark.parametrize('filters', [{'min_price':10,'max_price':10},{'distance_km':float('nan')},
                                    {'origin':{'latitude':0,'longitude':'100'}}, {'max_price':-1}])
def test_invalid_filters_rejected(tmp_path, filters):
    s=MapService(catalog(tmp_path,[restaurant()]))
    with pytest.raises(ValueError):
        s.matches(filters)


def test_hours_overnight_and_unknown_dietary(tmp_path):
    s=MapService(catalog(tmp_path,[restaurant(opening_intervals=[{'day':0,'opens':'22:00','closes':'02:00'}])]))
    row=s.catalog.rows['a']
    assert open_status(row,datetime(2026,11,24,1,tzinfo=ZoneInfo('Asia/Bangkok'))) is True
    assert open_status(row,datetime(2026,11,24,3,tzinfo=ZoneInfo('Asia/Bangkok'))) is False
    assert s.filtered({'halal':True}) == []
    assert s.filtered({'vegetarian':True}) == []


def make_router(tmp_path, ways=None, restrictions=None):
    # A square plus a foot-only diagonal; a route must follow these actual edges.
    lat,lon=CENTER
    nodes=[[1,lon,lat,{}],[2,lon+.001,lat,{}],[3,lon+.001,lat+.001,{}],[4,lon,lat+.001,{}]]
    ways=ways or [{'id':1,'nodes':[1,2,3],'tags':{'highway':'residential','oneway':'yes'}},
                 {'id':2,'nodes':[1,3],'tags':{'highway':'footway'}},
                 {'id':3,'nodes':[1,4,3],'tags':{'highway':'residential','access':'private'}}]
    path=tmp_path/'roads.gz'
    with gzip.open(path,'wt') as f:json.dump({'nodes':nodes,'ways':ways,'restrictions':restrictions or []},f)
    return Router(path)


def test_route_follows_edges_modes_and_estimated_speed(tmp_path):
    r=make_router(tmp_path)
    start,end=r.nodes[1],r.nodes[3]
    walking=r.route(start,end,'walking');driving=r.route(start,end,'driving');cycling=r.route(start,end,'bicycling')
    assert len(walking['geometry']['coordinates']) == 2
    assert len(driving['geometry']['coordinates']) == 3
    assert driving['distance_km'] > walking['distance_km']
    assert cycling['distance_km'] == driving['distance_km']
    assert driving['duration_minutes'] == round(driving['distance_km']/30*60,1)
    assert r.route(end,start,'walking')['geometry']['coordinates'][0] == list(reversed(end))
    with pytest.raises(ValueError,match='No connected route'):
        r.route(end,start,'driving')
    assert not allowed({'highway':'residential','access':'private'},'driving')


def test_restrictions_do_not_allow_prohibited_turn(tmp_path):
    ways=[{'id':1,'nodes':[1,2],'tags':{'highway':'residential'}},
          {'id':2,'nodes':[2,3],'tags':{'highway':'residential'}}]
    restriction={'tags':{'restriction':'no_right_turn'},'members':[
        {'role':'from','type':'way','ref':1},{'role':'via','type':'node','ref':2},{'role':'to','type':'way','ref':2}]}
    r=make_router(tmp_path,ways,[restriction])
    with pytest.raises(ValueError,match='No connected route'):
        r.route(r.nodes[1],r.nodes[3],'driving')
    assert r.route(r.nodes[1],r.nodes[3],'walking')


def test_no_route_fallback_and_cache_does_not_leak_access_offset(tmp_path):
    r=make_router(tmp_path)
    first=r.route(r.nodes[1],r.nodes[3],'walking')
    second=r.route((CENTER[0]-.0001,CENTER[1]),r.nodes[3],'walking')
    assert first['start_access_m'] == 0
    assert second['start_access_m'] > 0
    with pytest.raises(ValueError,match='No mapped road'):
        r.route((0,0),r.nodes[3],'walking')
    with pytest.raises(ValueError):
        r.route(r.nodes[1],r.nodes[3],'flying')


def test_navigation_destination_and_all_google_modes(tmp_path):
    s=MapService(catalog(tmp_path,[restaurant()]))
    from urllib.parse import parse_qs,urlsplit
    for mode,url in s.detail('a')['navigation_urls'].items():
        query=parse_qs(urlsplit(url).query)
        assert query['destination'] == [f'{CENTER[0]},{CENTER[1]}']
        assert query['travelmode'] == [mode]
        assert query['api'] == ['1']


def test_non_exact_price_is_not_a_budget_offer(tmp_path):
    s = MapService(catalog(tmp_path, [restaurant(menu_items=[
        {'display_name': 'Starting price only', 'price_thb': 50, 'price_type': 'starting_at'}])]))
    assert s.detail('a')['price_min'] is None
    assert s.filtered({'max_price': 60}) == []


def test_bad_category_array_is_reported_before_serving(tmp_path):
    c = Catalog(catalog(tmp_path, [restaurant(restaurant_categories=[None])]))
    assert not c.rows
    assert len(c.rejected) == 1


def test_wheel_bootstrap_uses_original_chip_choices(tmp_path):
    from app.constants import CUISINES, CATEGORIES
    s = MapService(catalog(tmp_path, [restaurant()]))
    config = s.bootstrap()
    assert [c['value'] for c in config['cuisine_choices']] == CUISINES
    assert [c['value'] for c in config['dish_type_choices']] == CATEGORIES
    assert config['spin_dish_count'] == 2


def test_wheel_filters_apply_to_the_same_dish(tmp_path, monkeypatch):
    rows = [restaurant(menu_items=[
        {'menu_item_id':'noodles', 'display_name':'Ramen', 'price_thb':100, 'cuisine':'japanese', 'category':'noodles'},
        {'menu_item_id':'rice', 'display_name':'Rice', 'price_thb':50, 'cuisine':'thai', 'category':'rice'},
        {'menu_item_id':'tea', 'display_name':'Tea', 'price_thb':20, 'cuisine':'thai', 'category':'drinks'}])]
    s = MapService(catalog(tmp_path,rows))
    impossible={'cuisines':['thai'], 'categories':['noodles'], 'max_price':60}
    assert s.matches(impossible)['restaurants'] == []
    assert s.spin(impossible)['selected'] is None
    eligible={'cuisines':['thai','japanese'], 'categories':['rice','noodles'], 'min_price':40,'max_price':80}
    assert s.matches(eligible)['dish_count'] == 1
    monkeypatch.setattr('app.map.service.random.random', lambda: .999)
    result=s.spin(eligible)
    assert result['selected']['menu_item_id']=='rice'
    assert result['selected']['dish_name']=='Rice'
    assert result['selected']['restaurant_id']==result['restaurant']['id']=='a'
    assert result['selected']['price_thb']==50


def test_wheel_uniform_dishes_surprise_uniform_restaurants(tmp_path, monkeypatch):
    rows=[restaurant('a',display_name='Shop A',menu_items=[{'display_name':'One','price_thb':40}]),
          restaurant('b',display_name='Shop B',menu_items=[{'display_name':str(i),'price_thb':50+i} for i in range(3)]),
          restaurant('closed',business_status='permanently_closed'),restaurant('no-menu',menu_items=[])]
    s=MapService(catalog(tmp_path,rows))
    monkeypatch.setattr('app.map.service.random.random',lambda:.4)
    # One flat dish array means .4 selects restaurant b's first dish.
    assert s.spin({})['selected']['restaurant_id']=='b'
    # Surprise uses a restaurant draw then a dish draw, so .4 selects a.
    result=s.surprise({'cuisines':['nonexistent'],'min_price':999,'max_price':1,'search':'missing','distance_km':0})
    assert result['selected']['restaurant_id']=='a'
    assert result['selected']['dish_name']=='One'


def test_dishes_without_a_price_join_the_wheel_only_without_a_budget(tmp_path):
    s=MapService(catalog(tmp_path,[restaurant(menu_items=[{'display_name':'No price','price_thb':None},
        {'display_name':'From price','price_thb':59,'price_type':'starting_at'}])]))
    assert s.matches({})['dish_count']==2
    names={s.spin({})['selected']['dish_name'] for _ in range(40)}
    assert names=={'No price','From price'}
    labels={s.surprise({})['selected']['price_label'] for _ in range(40)}
    assert labels=={'Price not listed','From ฿59'}
    assert s.spin({})['selected']['detail'].endswith(('Price not listed','From ฿59'))
    # With a budget nobody can tell if these fit, so the wheel has nothing.
    for budget in ({'max_price':100}, {'min_price':0}, {'min_price':10,'max_price':80}):
        assert s.matches(budget)['dish_count']==0
        assert s.spin(budget)['selected'] is None


def test_wheel_still_does_not_invent_a_menu(tmp_path):
    s=MapService(catalog(tmp_path,[restaurant(menu_items=[])]))
    assert s.matches({})['dish_count']==0
    assert s.spin({})['selected'] is None
    assert s.surprise({})['selected'] is None


def test_wheel_preserves_decimal_price_and_search_subset(tmp_path, monkeypatch):
    s=MapService(catalog(tmp_path,[restaurant(menu_items=[
        {'display_name':'Rice','price_thb':40.5}, {'display_name':'Tea','price_thb':25}])]))
    monkeypatch.setattr('app.map.service.random.random',lambda:.99)
    result=s.spin({'search':'Rice'})
    assert result['candidate_count']==1
    assert result['selected']['dish_name']=='Rice'
    assert result['selected']['detail'].endswith('฿40.5')


def test_map_emphasis_needs_a_real_filter_not_location(tmp_path):
    s=MapService(catalog(tmp_path,[restaurant()]))
    for payload in ({}, {'cuisines':[], 'categories':[], 'areas':[], 'min_price':'', 'max_price':''},
                    {'origin':{'latitude':CENTER[0],'longitude':CENTER[1]}}, {'campus':'','open_now':False}):
        result=s.matches(payload)
        assert result['filters_active'] is False
        assert all(not f['properties']['highlighted'] for f in result['geojson']['features'])
    for payload in ({'min_price':0}, {'max_price':100}, {'distance_km':1}, {'areas':['campus']}):
        result=s.matches(payload)
        assert result['filters_active'] is True
        assert all(f['properties']['highlighted'] for f in result['geojson']['features'])


def test_multiple_area_groups_union_then_intersect_dish_filters(tmp_path):
    rows=[restaurant('campus',area_groups=['campus']),
          restaurant('market',area_groups=['market_station']),
          restaurant('mall',area_groups=['central_salaya'])]
    s=MapService(catalog(tmp_path,rows))
    result=s.matches({'areas':['campus','market_station'],'max_price':70})
    assert {r['id'] for r in result['restaurants']}=={'campus','market'}
    assert len(s.bootstrap()['area_choices'])==8
    assert s.matches({'areas':['campus'],'max_price':10})['restaurants']==[]
    assert len(s.matches({})['restaurants'])==3


def test_area_classification_preserves_explicit_and_known_location_data(tmp_path):
    rows=[restaurant('explicit',area_groups=['tang_sin'],inside_university=False),
          restaurant('canteen',restaurant_categories=['university canteen']),
          restaurant('mall',inside_university=False,area_name='Central Salaya'),
          restaurant('unknown',inside_university=None,area_name=None)]
    s=MapService(catalog(tmp_path,rows))
    assert s.catalog.rows['explicit']['area_groups']==['tang_sin']
    assert set(s.catalog.rows['canteen']['area_groups'])=={'campus','canteens'}
    assert s.catalog.rows['mall']['area_groups']==['central_salaya']
    assert s.catalog.rows['unknown']['area_groups']==['other']
    assert s.catalog.rows['unknown']['area_group_source']=='unassigned_within_radius'
    with pytest.raises(ValueError):
        s.matches({'areas':['invented-zone']})


def test_google_handoff_does_not_force_a_travel_mode(tmp_path):
    from urllib.parse import urlsplit,parse_qs
    s=MapService(catalog(tmp_path,[restaurant()]))
    query=parse_qs(urlsplit(s.detail('a')['google_maps_url']).query)
    assert query=={'api':['1'],'destination':[f'{CENTER[0]},{CENTER[1]}']}
    assert 'speeds_kmh' not in s.bootstrap()
    assert not hasattr(s,'route')


def chain_rows():
    # Three Yoguruto branches about 0.5, 2 and 4 km north of campus, plus one other shop.
    def branch(rid, km, name='Yoguruto', **values):
        return restaurant(rid, display_name=name, latitude=CENTER[0] + km / 111.2, **values)
    return [branch('yog-far', 4), branch('yog-near', 0.5, name='  yoguruto '), branch('yog-mid', 2),
            branch('other', 3, name='Other Shop')]


def test_wheel_uses_only_the_nearest_branch_of_a_chain(tmp_path, monkeypatch):
    s = MapService(catalog(tmp_path, chain_rows()))
    picked = set()
    for number in (0, .2, .4, .6, .8, .99):
        monkeypatch.setattr('app.map.service.random.random', lambda: number)
        result = s.spin({})
        assert result['candidate_count'] == 4  # 2 dishes x (nearest Yoguruto + Other Shop)
        picked.add(result['selected']['restaurant_id'])
    assert picked == {'yog-near', 'other'}
    assert s.matches({})['dish_count'] == 4
    assert len(s.matches({})['restaurants']) == 4  # the map and list still show every branch


def test_nearest_branch_follows_the_users_location(tmp_path, monkeypatch):
    s = MapService(catalog(tmp_path, chain_rows()))
    monkeypatch.setattr('app.map.service.random.random', lambda: 0)
    monkeypatch.setattr('app.map.service.random.choice', lambda items: items[0])
    near_far_branch = {'origin': {'latitude': CENTER[0] + 4 / 111.2, 'longitude': CENTER[1]}}
    assert s.spin(near_far_branch)['selected']['restaurant_id'] == 'yog-far'
    assert s.surprise(near_far_branch)['selected']['restaurant_id'] == 'yog-far'
    assert s.pick(near_far_branch)['restaurant']['id'] == 'yog-far'
    assert s.surprise({})['selected']['restaurant_id'] == 'yog-near'


def test_a_closer_branch_without_matching_dishes_is_skipped(tmp_path, monkeypatch):
    rows = chain_rows()
    rows[1]['menu_items'] = [{'menu_item_id': 'tea', 'display_name': 'Tea', 'price_thb': 20}]
    s = MapService(catalog(tmp_path, rows))
    monkeypatch.setattr('app.map.service.random.random', lambda: 0)
    result = s.spin({'min_price': 50, 'max_price': 70})
    assert result['selected']['restaurant_id'] == 'yog-mid'
    assert result['candidate_count'] == 2


def test_totals_count_each_chain_and_each_dish_once(tmp_path):
    # Three Yoguruto branches sell the same Noodles and Tea; one also sells a large Tea.
    rows = chain_rows()
    rows[2]['menu_items'] = rows[2]['menu_items'] + [
        {'menu_item_id': 'yog-mid-3', 'display_name': 'Tea', 'variant': 'large', 'price_thb': 30}]
    s = MapService(catalog(tmp_path, rows))
    totals = s.bootstrap()
    assert (totals['count'], totals['menu_count']) == (4, 9)
    assert totals['unique_restaurant_count'] == 2  # Yoguruto and Other Shop
    assert totals['unique_menu_count'] == 5  # Yoguruto: Noodles, Tea, Tea (large); Other Shop: Noodles, Tea
    result = s.matches({})
    assert (len(result['restaurants']), result['restaurant_count']) == (4, 2)
