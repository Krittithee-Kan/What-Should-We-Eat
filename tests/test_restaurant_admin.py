"""Mapped catalog editor validation and transport; no writes to the real database."""
import json
from types import SimpleNamespace
import pytest

from app.data import restaurant_admin as admin, postgres_catalog
from app.logic.manage import validate, InvalidForm
from app.map.geo import CENTER, distance


def form(**updates):
    return dict(name='Test restaurant',latitude=CENTER[0],longitude=CENTER[1],
                area_id='campus',menu=[],**updates)


def dish(**updates):
    return dict(dish='Rice',cuisine='thai',category='rice',price='',**updates)


def test_unknown_price_and_empty_menu_are_preserved():
    assert validate(form(),'add')['menu']==[]
    row=validate(dict(form(),menu=[dish()]),'add')['menu'][0]
    assert row['price'] is None and row['price_type']=='unknown' and row['is_new']


@pytest.mark.parametrize('price',[0,-1,'1.5','NaN','Infinity',True,{},'1000000001'])
def test_invalid_menu_prices_are_rejected(price):
    with pytest.raises(InvalidForm):
        validate(dict(form(),menu=[dict(dish(),price=price)]),'add')


def test_edit_preserves_ids_variants_and_price_qualifiers():
    menu=dict(dish(),id='imported-dish',variant='Large',price='120',price_type='starting_at',sales_channel='delivery')
    result=validate(dict(form(),id='imported-restaurant',revision='old',menu=[menu]),'update')
    assert result['menu'][0]==dict(menu,price=120,is_new=False)


@pytest.mark.parametrize('updates',[
    {'latitude':True}, {'longitude':'NaN'}, {'latitude':14.5}, {'latitude':''},
    {'area_id':'invented'}, {'name':''}, {'name':'bad\x00name'}, {'menu':{}},
    {'menu':[dict(dish(),cuisine='invented')]},
    {'menu':[dict(dish(),id='a'),dict(dish(),id='a')]},
])
def test_invalid_editor_fields(updates):
    with pytest.raises(InvalidForm):validate(dict(form(),**updates),'add')


def test_update_and_delete_require_revision():
    for action in ('update','delete'):
        with pytest.raises(InvalidForm):validate(dict(form(),id='existing'),action)


def configure(monkeypatch,tmp_path):
    config=tmp_path/'database.env';config.write_text('POSTGRES_PASSWORD=unit-secret\n')
    monkeypatch.setattr(postgres_catalog,'CONFIG',config)
    monkeypatch.delenv('MAP_DATA_PATH',raising=False)


def test_user_input_is_encoded_as_json_not_sql(monkeypatch,tmp_path):
    configure(monkeypatch,tmp_path);calls=[]
    def run(args,**kwargs):
        calls.append((args,kwargs));return SimpleNamespace(returncode=0,stdout='{"id":"safe"}')
    monkeypatch.setattr(admin.subprocess,'run',run)
    value="O'Brien'); DROP TABLE restaurants; -- \\! echo secret"
    admin.detail(value)
    args,kwargs=calls[0]
    assert value not in kwargs['input']
    assert json.dumps({'id':value},ensure_ascii=False).encode().hex() in kwargs['input']
    assert 'unit-secret' not in str(args) and kwargs['env']['PGPASSWORD']=='unit-secret'


@pytest.mark.parametrize('response',[
    SimpleNamespace(returncode=1,stdout='',stderr='secret'),
    SimpleNamespace(returncode=0,stdout='not JSON secret',stderr=''),
])
def test_database_failures_hide_internal_details(monkeypatch,tmp_path,response):
    configure(monkeypatch,tmp_path)
    monkeypatch.setattr(admin.subprocess,'run',lambda *a,**k:response)
    with pytest.raises(OSError,match='Restaurant management is unavailable'):
        admin.detail('id')


def test_stale_edit_response_becomes_conflict(monkeypatch,tmp_path):
    configure(monkeypatch,tmp_path)
    monkeypatch.setattr(admin.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=0,stdout='{"status":409,"error":"Reload Edit"}'))
    with pytest.raises(admin.ConflictError):admin.detail('id')


def test_demo_mode_cannot_write_database(monkeypatch):
    monkeypatch.setenv('MAP_DATA_PATH','data/map_demo.json')
    with pytest.raises(ValueError,match='database mode'):admin.mutate('add',form())


def test_search_uses_encoded_literal_not_sql_wildcards(monkeypatch):
    calls=[]
    def query(sql):calls.append(sql);return {'restaurants':[]}
    monkeypatch.setattr(admin,'query',query)
    value="O'Brien_%"
    admin.bootstrap(value)
    assert value not in calls[-1] and 'strpos' in calls[-1]
    assert json.dumps({'search':value}).encode().hex() in calls[-1]


def test_restore_requires_existing_id_and_revision():
    with pytest.raises(InvalidForm):validate({'id':'deleted'},'restore')
    assert validate({'id':'deleted','revision':'old'},'restore')=={'id':'deleted','revision':'old'}


def test_restore_list_excludes_source_withdrawals(monkeypatch):
    calls=[]
    def query(sql):calls.append(sql);return {'restaurants':[]}
    monkeypatch.setattr(admin,'query',query)
    admin.bootstrap(deleted=True)
    assert 'NOT r.active' in calls[-1] and "e.action='delete'" in calls[-1]


def test_bootstrap_includes_pending_proposal_state(monkeypatch):
    calls=[]
    result={'restaurants':[{'id':'slowbar','has_pending_proposal':True}]}
    monkeypatch.setattr(admin,'query',lambda sql:calls.append(sql) or result)

    response=admin.bootstrap('1980 Slowbar Coffee')

    assert response['restaurants'][0]['has_pending_proposal'] is True
    assert 'restaurant_change_proposals' in calls[-1]
    assert "p.status='pending'" in calls[-1]
    assert "'has_pending_proposal', has_pending_proposal" in calls[-1]


def test_stale_proposal_is_rejected_before_no_change_comparison(monkeypatch):
    monkeypatch.setenv('TRUSTED_VOTER_IDS', '1')
    from app.data import restaurant_changes
    from app.logic.restaurant_changes import NothingChangedError
    current = dict(form(), id='existing', revision='current')
    monkeypatch.setattr(restaurant_changes, 'detail', lambda rid: current)
    def no_write(*args):
        raise AssertionError('Invalid proposals must never reach SQL')
    monkeypatch.setattr(restaurant_changes, 'query', no_write)
    with pytest.raises(admin.ConflictError, match='changed while you were editing'):
        restaurant_changes.propose('update', dict(current, revision='stale'), {'id': 1})
    with pytest.raises(NothingChangedError):
        restaurant_changes.propose('update', current, {'id': 1})
