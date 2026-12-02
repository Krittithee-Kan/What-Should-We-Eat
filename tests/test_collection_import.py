"""Reject fabricated price placeholders and unsafe collection metadata before SQL."""
import importlib
from pathlib import Path

import pytest


@pytest.fixture
def collection(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'database'))
    return importlib.import_module('import_collection')


def payload():
    return dict(dataset_key='collection-test', parents=[], zip_mappings=[],
        restaurants=[dict(id='restaurant', name='Test restaurant', latitude=13.79437473,
            longitude=100.32180011, location_accuracy='approximate_source_point',
            source_url='https://example.org/restaurant', checked_at='2026-12-02')],
        menus=[dict(id='menu', restaurant_id='restaurant', dish='Rice', variant=None,
            dish_type='rice', cuisine='thai', price_thb=None, price_type='unknown',
            price_status='unpriced', price_scope='branch', sales_channel='unknown',
            source_url='https://example.org/menu', checked_at='2026-12-02',
            name_method='collector_translation', current_price_status='unknown')])


def test_null_prices_remain_unknown(collection):
    data = payload()
    collection.validate(data)
    assert data['menus'][0]['price_thb'] is None


@pytest.mark.parametrize('amount', [0, -1, 1.5, float('nan'), float('inf'), True])
def test_invalid_prices_are_rejected_without_rounding(collection, amount):
    data = payload()
    data['menus'][0].update(price_thb=amount, price_type='exact', price_status='source_listed')
    with pytest.raises(ValueError):
        collection.validate(data)


@pytest.mark.parametrize('change', [dict(price_scope='brand'),
    dict(current_price_status='verified_current'), dict(source_url=None),
    dict(sales_channel='assumed_dine_in'), dict(price_type='exact')])
def test_evidence_cannot_be_silently_upgraded_or_misassigned(collection, change):
    data = payload()
    data['menus'][0].update(change)
    with pytest.raises(ValueError):
        collection.validate(data)


def test_outside_radius_is_rejected(collection):
    data = payload()
    data['restaurants'][0]['latitude'] = 14.1
    with pytest.raises(ValueError):
        collection.validate(data)


def test_duplicate_ids_are_rejected(collection):
    data = payload()
    data['menus'].append(dict(data['menus'][0]))
    with pytest.raises(ValueError):
        collection.validate(data)


def test_future_inspection_date_is_rejected(collection):
    data = payload()
    data['menus'][0]['checked_at'] = '2099-01-01T00:00:00+00:00'
    with pytest.raises(ValueError):
        collection.validate(data)


def test_withdrawal_cannot_also_be_an_incoming_menu(collection):
    data = payload()
    data['withdrawn_menus'] = [dict(id='menu', reason='An add-on', source_url='https://example.org/menu')]
    with pytest.raises(ValueError):
        collection.validate(data)


def test_italian_menu_can_be_imported(collection):
    data = payload()
    data['menus'][0].update(dish='Pasta', cuisine='italian')
    collection.validate(data)
