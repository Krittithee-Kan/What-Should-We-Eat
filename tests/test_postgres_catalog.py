"""Database adapter and refresh acceptance; fixtures never enter the real database."""
import importlib
import json
from types import SimpleNamespace
import pytest
from app.data import postgres_catalog
from app.map.geo import CENTER
from app.map.service import MapService


def database_row(menu=None):
    return {'id':'unit-restaurant','name':'Unit restaurant','parent_location':'Central Salaya',
            'latitude':CENTER[0],'longitude':CENTER[1],
            'location_accuracy':'approximate_provider_branch_pin',
            'menu':[] if menu is None else menu}


def configure(monkeypatch, tmp_path):
    path = tmp_path/'database.env'
    path.write_text('WSWE_APP_PASSWORD=unit-test-secret\n')
    monkeypatch.setattr(postgres_catalog, 'CONFIG', path)
    monkeypatch.delenv('MAP_DATA_PATH', raising=False)


def test_readonly_query_adapts_dish_type_and_keeps_unknown_price(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    calls = []
    menu = [{'id':'unit-menu','dish':'Unit noodles','dish_type':'noodles','cuisine':'japanese','price_thb':None,
             'variant':'large','price_status':'source_listed','current_price_status':'unknown'}]
    def run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(returncode=0, stdout=json.dumps([database_row(menu)]), stderr='')
    monkeypatch.setattr(postgres_catalog.subprocess, 'run', run)
    service = MapService()
    detail = service.detail('unit-restaurant')
    assert detail['parent_location'] == 'Central Salaya'
    assert detail['vegetarian_available'] is None
    assert detail['halal_verified'] is None
    assert detail['menu_items'][0]['category'] == 'noodles'
    assert detail['menu_items'][0]['price_thb'] is None
    assert detail['menu_items'][0]['variant'] == 'large'
    assert detail['menu_items'][0]['price_status'] == 'source_listed'
    assert detail['menu_items'][0]['current_price_status'] == 'unknown'
    # A dish without a price can still be spun when no budget is set.
    assert service.bootstrap()['spin_dish_count'] == 1
    args, kwargs = calls[0]
    assert 'wswe_app' in args and 'wswe_owner' not in args
    assert 'unit-test-secret' not in str(args)
    assert kwargs['env']['PGPASSWORD'] == 'unit-test-secret'
    assert kwargs['input'] == postgres_catalog.QUERY
    assert kwargs['timeout'] == 10


@pytest.mark.parametrize('response', [
    SimpleNamespace(returncode=1, stdout='', stderr='secret server error'),
    SimpleNamespace(returncode=0, stdout='invalid JSON secret server error', stderr=''),
    SimpleNamespace(returncode=0, stdout='{}', stderr=''),
])
def test_database_failure_is_sanitized_and_never_demo(monkeypatch, tmp_path, response):
    configure(monkeypatch, tmp_path)
    monkeypatch.setattr(postgres_catalog.subprocess, 'run', lambda *a, **k: response)
    with pytest.raises(OSError, match=r'^Restaurant database is unavailable\.$'):
        MapService()


def test_missing_credentials_does_not_enable_demo(monkeypatch, tmp_path):
    monkeypatch.setattr(postgres_catalog, 'CONFIG', tmp_path/'missing.env')
    monkeypatch.delenv('MAP_DATA_PATH', raising=False)
    with pytest.raises(OSError):
        MapService()


def test_refresh_picks_up_added_menu_without_restart_and_fails_closed(monkeypatch):
    module = importlib.import_module('app.map.service')
    monkeypatch.delenv('MAP_DATA_PATH', raising=False)
    monkeypatch.setattr(module, '_service', None)
    monkeypatch.setattr(module, '_service_source', None)
    monkeypatch.setattr(module, '_service_loaded_at', 0)
    clock = [100.0]
    monkeypatch.setattr(module.time, 'monotonic', lambda: clock[0])
    snapshots = [[database_row()], [dict(database_row(), menu_items=[
        {'id':'unit-menu','dish':'Unit noodles','category':'noodles','cuisine':'japanese','price_thb':80}])]]
    monkeypatch.setattr(postgres_catalog, 'load_rows', lambda: snapshots.pop(0))
    first = module.service()
    assert len(first.filtered({})) == 1 and first.bootstrap()['spin_dish_count'] == 0
    assert module.service() is first
    clock[0] += module.DATABASE_REFRESH_SECONDS + 1
    refreshed = module.service()
    assert refreshed is not first
    assert refreshed.bootstrap()['spin_dish_count'] == 1
    assert len(refreshed.filtered({'categories':['noodles'],'cuisines':['japanese']})) == 1
    def unavailable():
        raise OSError('Restaurant database is unavailable.')
    monkeypatch.setattr(postgres_catalog, 'load_rows', unavailable)
    clock[0] += module.DATABASE_REFRESH_SECONDS + 1
    with pytest.raises(OSError):
        module.service()


def test_explicit_file_catalog_does_not_query_postgres(monkeypatch, tmp_path):
    path = tmp_path/'restaurants.json'
    path.write_text(json.dumps([database_row()]))
    def unexpected():
        raise AssertionError('Explicit file catalog must not access PostgreSQL')
    monkeypatch.setattr(postgres_catalog, 'load_rows', unexpected)
    assert MapService(path).bootstrap()['count'] == 1


def test_campus_distance_is_independent_of_user_location(monkeypatch):
    monkeypatch.delenv('MAP_DATA_PATH', raising=False)
    monkeypatch.setattr(postgres_catalog, 'load_rows', lambda: [database_row()])
    row = MapService().detail('unit-restaurant', {'origin':{'latitude':13.80,'longitude':100.33}})
    assert row['distance_from_university_km'] == 0
    assert row['distance_km'] > 0
