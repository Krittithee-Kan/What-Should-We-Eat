"""Area imports must reject ambiguous or unsupported assignments before mutation."""
import importlib
from pathlib import Path

import pytest


@pytest.fixture
def importer(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'database'))
    return importlib.import_module('import_areas')


def payload():
    return dict(dataset_key='areas-test', assignments=[dict(restaurant_id='one',
        area_id='tang_sin', method='source_address',
        source_url='https://example.org/place', reason='Address identifies Tang Sin.')])


@pytest.mark.parametrize('change', [dict(area_id='invented'), dict(source_url=''),
                                  dict(reason=''), dict(method='')])
def test_untraceable_or_unknown_areas_rejected(importer, change):
    data = payload()
    data['assignments'][0].update(change)
    with pytest.raises(ValueError):
        importer.validate(data)


def test_conflicting_assignments_rejected(importer):
    data = payload()
    data['assignments'].append(dict(data['assignments'][0], area_id='campus'))
    with pytest.raises(ValueError):
        importer.validate(data)
