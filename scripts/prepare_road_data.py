"""Prepare a compact, attributed OSM extract; no network or paid services.
Usage: python scripts/prepare_road_data.py input.json|input.osm output.json.gz
Input: OSM API XML, an Overpass elements object, or a JSON list of OSM elements.
"""
import gzip
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


def read_elements(path):
    if path.suffix in ('.osm', '.xml'):
        result = []
        for el in ET.parse(path).getroot():
            if el.tag not in ('node', 'way', 'relation'):
                continue
            row = {'type': el.tag, 'id': int(el.attrib['id']),
                   'tags': {t.attrib['k']: t.attrib['v'] for t in el.findall('tag')}}
            if el.tag == 'node':
                row.update(lon=float(el.attrib['lon']), lat=float(el.attrib['lat']))
            elif el.tag == 'way':
                row['nodes'] = [int(n.attrib['ref']) for n in el.findall('nd')]
            else:
                row['members'] = [dict(m.attrib, ref=int(m.attrib['ref'])) for m in el.findall('member')]
            result.append(row)
        return result
    data = json.loads(path.read_text())
    return data.get('elements', []) if isinstance(data, dict) else data


def prepare(elements):
    elements = list({(e["type"], e["id"]): e for e in elements}.values())
    ways = [dict(id=e['id'], nodes=e['nodes'], tags=e.get('tags', {})) for e in elements
            if e['type'] == 'way' and e.get('tags', {}).get('highway')]
    used = {n for w in ways for n in w['nodes']}
    nodes = [[e['id'], e['lon'], e['lat'], e.get('tags', {})] for e in elements
             if e['type'] == 'node' and e['id'] in used]
    restrictions = [e for e in elements if e['type'] == 'relation'
                    and e.get('tags', {}).get('type') == 'restriction']
    return {'schema_version': 1, 'prepared_at': datetime.now(timezone.utc).isoformat(),
            'source': 'https://www.openstreetmap.org/copyright',
            'attribution': '© OpenStreetMap contributors', 'license': 'ODbL-1.0',
            'purpose': 'Local route preview; not turn-by-turn navigation',
            'bbox': [min(n[1] for n in nodes), min(n[2] for n in nodes),
                     max(n[1] for n in nodes), max(n[2] for n in nodes)],
            'nodes': nodes, 'ways': ways, 'restrictions': restrictions}


if __name__ == '__main__':
    data = prepare(read_elements(Path(sys.argv[1])))
    with gzip.open(sys.argv[2], 'wt', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print({k: len(data[k]) for k in ('nodes', 'ways', 'restrictions')})
