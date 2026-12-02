"""Bulk archive import preserves known, unknown, starting and promotional prices."""
import importlib
from pathlib import Path
import pytest
from app.map.service import MapService
from app.map.geo import CENTER


@pytest.fixture
def bulk(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'database'))
    return importlib.import_module('import_zip_bulk')


def row(**updates):
    return dict(price_status='source_listed',price='80',price_type='merchant_listed',variant='',**updates)


def test_unpriced_does_not_turn_into_zero_or_a_placeholder_price(bulk):
    assert bulk.price_fields(dict(row(),price_status='unpriced',price=''))==(None,'unknown')
    assert bulk.price_fields(dict(row(),price_status='unpriced',price='123'))==(None,'unknown')
    assert bulk.price_fields(dict(row(),price='0'))==(0,'exact')


def test_starting_and_promotion_are_not_exact_prices(bulk):
    assert bulk.price_fields(row())==(80,'exact')
    assert bulk.price_fields(dict(row(),variant='ราคาเริ่มต้น'))==(80,'starting_at')
    assert bulk.price_fields(dict(row(),price_type='promotion'))==(80,'promotion')


@pytest.mark.parametrize('value',['1.5','-1','NaN','Infinity'])
def test_invalid_prices_are_not_rounded_or_accepted(bulk,value):
    with pytest.raises(ValueError):bulk.price_fields(dict(row(),price=value))


def test_synthetic_prices_are_rejected(bulk):
    with pytest.raises(ValueError):bulk.price_fields(dict(row(),price_status='estimated'))


def test_brand_and_starting_prices_are_browsable_and_join_the_wheel_only_without_a_budget(monkeypatch):
    from app.data import postgres_catalog
    restaurant={'id':'unit','name':'Unit restaurant','latitude':CENTER[0],'longitude':CENTER[1],
                'menu_items':[{'id':'unknown','dish':'Unknown price','price_thb':None,'price_type':'unknown'},
                              {'id':'starting','dish':'Starting price','price_thb':80,'price_type':'starting_at'},
                              {'id':'exact','dish':'Exact price','price_thb':90,'price_type':'exact','category':'rice','cuisine':'thai'}],
                'brand_menu':[{'id':'brand','dish':'Brand price','price_thb':50,'price_type':'exact',
                              'price_status':'source_listed','sales_channel':'unknown','dish_type':'rice','cuisine':'thai'}]}
    monkeypatch.delenv('MAP_DATA_PATH',raising=False)
    monkeypatch.setattr(postgres_catalog,'load_rows',lambda:[restaurant])
    service=MapService();detail=service.detail('unit')
    assert detail['menu_count']==3 and detail['brand_menu_count']==1
    assert detail['menu_items'][1]['price_thb'] is None
    assert detail['menu_items'][1]['listed_price_thb']==80
    # No budget: every branch dish can be spun, even without an exact price. Brand menus never are.
    assert service.bootstrap()['spin_dish_count']==3
    # With a budget only the exact price can be checked.
    assert service.spin({'max_price':100})['candidate_count']==1
    assert service.spin({'max_price':100})['selected']['menu_item_id']=='exact'
