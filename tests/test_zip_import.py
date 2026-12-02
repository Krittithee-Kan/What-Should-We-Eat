"""ZIP admission checks use isolated test archives, never the real database."""
import csv
import hashlib
import importlib
import io
import json
from pathlib import Path
import zipfile

import pytest


@pytest.fixture
def archive(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'database'))
    module = importlib.import_module('import_zip')
    monkeypatch.setattr(module, 'DEFAULT_RELEASE', tmp_path)
    digest = lambda data: hashlib.sha256(data).hexdigest()
    image = b'Unit evidence bytes; no real restaurant claim'
    page = b'<img src="unit.jpg">'
    (tmp_path/'image').write_bytes(image)
    (tmp_path/'page').write_bytes(page)
    source = dict(restaurant_id='unit-restaurant',item_name='Unit dish',price_status='source_listed',
                  currency='THB',price='180',source_url='https://example.test/unit.jpg',
                  price_source_url='https://example.test/unit.jpg')
    def csv_text(rows):
        out=io.StringIO();writer=csv.DictWriter(out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        return out.getvalue()
    path=tmp_path/'unit.zip'
    with zipfile.ZipFile(path,'w') as z:
        files={'manifest.json':json.dumps({'data_version':'1.11.0-real'}),
               'restaurants.csv':csv_text([{'restaurant_id':f'unit-{i}'} for i in range(200)]),
               'menu_items.csv':csv_text([source]+[dict(source,price_status='unpriced',price='') for _ in range(879)]),
               'source_rights.csv':'domain,reuse_status\nexample.test,unit_test\n',
               'verification_audit.csv':'restaurant_id,status\nunit-restaurant,unit_test\n','README.md':'Test fixture'}
        for name,body in files.items():z.writestr('app_v1_real/'+name,body)
    review={'zip_file':str(path),'zip_sha256':digest(path.read_bytes()),
            'identity_mapping':[{'source_restaurant_id':'unit-restaurant','canonical_restaurant_id':'canonical-unit',
                                 'evidence_urls':['https://example.test/identity']}],
            'menus':[{'zip_menu_row':1,'source_restaurant_id':'unit-restaurant','canonical_restaurant_id':'canonical-unit',
                      'original_item_name':'Unit dish','dish':'Unit dish','variant':None,'price_thb':330,
                      'dish_type':'soup','cuisine':'thai','source_url':'https://example.test/menu',
                      'source_image_url':'https://example.test/unit.jpg','evidence_file':'image',
                      'evidence_sha256':digest(image),'page_evidence_file':'page','page_evidence_sha256':digest(page),
                      'price_status':'source_listed','current_price_status':'unknown','checked_at':'2026-12-02T00:00:00Z'}]}
    review_path=tmp_path/'review.json'
    def prepare():
        review_path.write_text(json.dumps(review))
        return module.prepare(review_path)
    return review,prepare


def test_corrected_price_retains_original_and_stable_id(archive):
    _,prepare=archive
    payload=prepare();again=prepare()
    assert len(payload['original_menus'])==880 and len(payload['restaurants'])==200
    assert payload['menus'][0]['price_thb']==330
    assert payload['menu_evidence'][0]['original_price_thb']=='180'
    assert payload['menu_evidence'][0]['price_correction'] is True
    assert payload['menu_evidence'][0]['current_price_status']=='unknown'
    assert payload['menus']==again['menus']
    assert all(row['price']=='' for row in payload['original_menus'][1:])


@pytest.mark.parametrize('field,value',[
    ('price_thb',0),('price_thb',1.5),('canonical_restaurant_id','different-branch'),
    ('source_image_url','https://example.test/different.jpg'),
    ('current_price_status','verified_current'),('evidence_sha256','changed')])
def test_reject_unreviewed_changes(archive,field,value):
    review,prepare=archive
    review['menus'][0][field]=value
    with pytest.raises(ValueError):prepare()


def test_reject_archive_change(archive):
    review,prepare=archive
    review['zip_sha256']='changed'
    with pytest.raises(ValueError,match='checksum'):prepare()
