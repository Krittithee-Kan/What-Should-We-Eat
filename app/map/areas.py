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
