"""Stable discovery groups; explicit catalog assignments override known place metadata."""
import re

AREA_CHOICES = [
    ('campus', 'University campus & MUIC'),
    ('canteens', 'MLC & SH canteens and food stalls'),
    ('entrances', 'University frontage & entrances'),
    ('tang_sin', 'Soi Tang Sin & dormitories'),
    ('market_station', 'Salaya Market & railway station'),
    ('fourth_one', 'The Fourth Salaya'),
    ('central_salaya', 'Central Salaya'),
    ('other', 'Other areas within 10 km'),
]
AREA_IDS = {key for key, _ in AREA_CHOICES}


def groups_for(row, categories):
    explicit = row.get('area_groups')
    if explicit is not None:
        import json
        if isinstance(explicit, str):
            explicit = json.loads(explicit)
        if not isinstance(explicit, list) or any(not isinstance(key, str) or key not in AREA_IDS for key in explicit):
            raise ValueError('area_groups must contain supported area IDs')
        if explicit:
            return list(dict.fromkeys(explicit)), 'catalog'
    # Only use location metadata, not the restaurant brand name or guessed polygons.
    text = ' '.join(str(row.get(key) or '') for key in ('area_name', 'building_name', 'campus_zone', 'branch_name')).casefold()
    groups = []
    if row.get('inside_university') is True or re.search(r'\bmuic\b', text):
        groups.append('campus')
    if ('campus' in groups and any(c in {'university canteen', 'canteen', 'food_court', 'food court'} for c in categories)) or re.search(r'\b(?:mlc|sh)\b', text):
        groups.append('canteens')
    aliases = {
        'entrances': ('หน้ามหาวิทยาลัย', 'หน้ามหิดล', 'university entrance', 'mahidol gate'),
        'tang_sin': ('ตั้งสิน', 'tang sin', 'tangsin', 'dormitor', 'หอพัก', 'salaya one', 'salayaone'),
        'market_station': ('ตลาดศาลายา', 'สถานีรถไฟศาลายา', 'salaya market', 'salaya railway', 'salaya station'),
        'fourth_one': ('the fourth',),
        'central_salaya': ('central salaya', 'central plaza salaya', 'เซ็นทรัลศาลายา', 'เซ็นทรัล ศาลายา'),
    }
    for key, terms in aliases.items():
        if any(term in text for term in terms):
            groups.append(key)
    return (groups, 'location_metadata') if groups else (['other'], 'unassigned_within_radius')

# Approximate navigation extents and label anchors from the local mapped catalog.
# These describe discovery areas, not administrative boundaries.
AREA_MAP_VIEWS = [
    {'value':'campus', 'bounds':[[100.3187,13.7886],[100.3267,13.7986]],
     'labels':[{'text':'University campus & MUIC','point':[100.3218,13.7944]}]},
    {'value':'canteens', 'bounds':[[100.3210,13.7929],[100.3256,13.7942]],
     'labels':[{'text':'MLC & SH canteens and food stalls','point':[100.32535,13.79322]}]},
    {'value':'entrances', 'bounds':[[100.3172,13.7941],[100.3292,13.8016]],
     'labels':[{'text':'University frontage & entrances','point':[100.32765,13.79702]}]},
    {'value':'tang_sin', 'bounds':[[100.3108,13.7928],[100.3130,13.8017]],
     'labels':[{'text':'Soi Tang Sin & dormitories','point':[100.31203,13.79792]},
               {'text':'Salaya One','point':[100.31187,13.80122]}]},
    {'value':'market_station', 'bounds':[[100.3212,13.8013],[100.3275,13.8031]],
     'labels':[{'text':'Salaya Market & railway station','point':[100.32614,13.80187]}]},
    {'value':'fourth_one', 'bounds':[[100.3292,13.7578],[100.3302,13.7593]],
     'labels':[{'text':'The Fourth Salaya','point':[100.32984,13.75865]}]},
    {'value':'central_salaya', 'bounds':[[100.2750,13.7860],[100.2776,13.7880]],
     'labels':[{'text':'Central Salaya','point':[100.2766,13.7873]}]},
]


def map_views():
    labels = dict(AREA_CHOICES)
    return [dict(view, label=labels[view['value']]) for view in AREA_MAP_VIEWS]
