"""Named map areas and camera extents stay consistent with catalog groups."""
from app.map.areas import AREA_IDS, map_views
from app.map.geo import CENTER, distance

def test_navigation_has_seven_areas_and_geographic_labels():
    views=map_views()
    assert {v['value'] for v in views}==AREA_IDS-{'other'}
    for view in views:
        (west,south),(east,north)=view['bounds']
        assert west<east and south<north
        for label in view['labels']:
            lon,lat=label['point']
            assert west<=lon<=east and south<=lat<=north
            assert distance(CENTER,(lat,lon))<10


def test_salaya_one_is_grouped_with_tang_sin():
    from app.map.areas import groups_for, AREA_CHOICES
    assert groups_for({'area_name':'Salaya One'},[])[0]==['tang_sin']
    assert groups_for({'area_name':'The Fourth Salaya'},[])[0]==['fourth_one']
    assert dict(AREA_CHOICES)['fourth_one']=='The Fourth Salaya'
