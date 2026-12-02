"""Conservative local OSM routing for previews; no traffic or external API calls.

A* state includes the incoming way for via-node restrictions. Complex/conditional
restrictions conservatively disable affected approaches. Unknown road quality,
closures and missing OSM restrictions remain limitations, documented in MAP_DATA.
"""
import gzip
import heapq
import json
import math
import threading
import time
from collections import defaultdict, OrderedDict
from .geo import coordinate, distance

SPEEDS = {'walking': 4.5, 'bicycling': 15, 'driving': 30}
DENIED = {'no', 'private', 'customers', 'delivery', 'agricultural', 'forestry', 'permit'}
CAR_ROADS = {'motorway', 'motorway_link', 'trunk', 'trunk_link', 'primary', 'primary_link',
             'secondary', 'secondary_link', 'tertiary', 'tertiary_link', 'unclassified',
             'residential', 'living_street', 'service', 'road'}


def allowed(tags, mode, node=False):
    access = tags.get('access')
    keys = {'walking': ['foot'], 'bicycling': ['vehicle', 'bicycle'],
            'driving': ['vehicle', 'motor_vehicle', 'motorcar']}[mode]
    for key in keys:
        access = tags.get(key, access)
    if access in DENIED:
        return False
    if any(tags.get(k + ':conditional') for k in ['access'] + keys):
        return False  # Do not guess time-dependent access.
    if node:
        barrier = tags.get('barrier')
        if barrier in {'wall', 'fence', 'block', 'jersey_barrier'}:
            return False
        if barrier and barrier not in {'entrance', 'cattle_grid', 'kerb'} and mode == 'driving':
            return access in {'yes', 'permissive', 'designated'}
        return True
    road = tags.get('highway')
    if tags.get('area') == 'yes' or road in {'construction', 'proposed', 'raceway'}:
        return False
    if mode == 'driving':
        return road in CAR_ROADS or access in {'yes', 'designated'} and road == 'track'
    if road in {'motorway', 'motorway_link', 'trunk', 'trunk_link'}:
        return tags.get('foot' if mode == 'walking' else 'bicycle') in {'yes', 'designated'}
    if mode == 'bicycling' and road in {'steps', 'footway', 'pedestrian'}:
        return tags.get('bicycle') in {'yes', 'designated', 'permissive'}
    return bool(road) and road not in {'platform', 'corridor', 'elevator', 'bus_guideway'}


def direction(tags, mode):
    if mode == 'walking':
        value = tags.get('oneway:foot', 'no')
    else:
        value = tags.get('oneway', 'yes' if tags.get('junction') == 'roundabout' else 'no')
        if mode == 'bicycling':
            value = tags.get('oneway:bicycle', value)
    return -1 if value == '-1' else 1 if value in {'yes', '1', 'true'} else 0


class Router:
    def __init__(self, path):
        with gzip.open(path, 'rt', encoding='utf-8') as file:
            raw = json.load(file)
        self.nodes = {n[0]: (n[2], n[1]) for n in raw['nodes']}
        self.node_tags = {n[0]: n[3] for n in raw['nodes'] if len(n) > 3 and n[3]}
        self.ways = raw['ways']
        self.relations = raw.get('restrictions', [])
        self.graphs = {}
        self.lock = threading.Lock()
        self.cache = OrderedDict()

    def graph(self, mode):
        with self.lock:
            if mode not in self.graphs:
                self.graphs[mode] = self._build(mode)
            return self.graphs[mode]

    def _build(self, mode):
        graph, cells = defaultdict(list), defaultdict(list)
        restrictions, blocked = defaultdict(list), set()
        for r in self.relations:
            tags = r.get('tags', {})
            exceptions = set(tags.get('except', '').split(';'))
            if {'walking': 'foot', 'bicycling': 'bicycle', 'driving': 'motorcar'}[mode] in exceptions:
                continue
            generic = tags.get('restriction') if mode != 'walking' else None
            kind = tags.get('restriction:' + {'walking': 'foot', 'bicycling': 'bicycle', 'driving': 'motorcar'}[mode], generic)
            conditional = any('conditional' in k for k in tags) and mode != 'walking'
            if not kind and not conditional:
                continue
            members = r.get('members', [])
            frm = [m['ref'] for m in members if m['role'] == 'from' and m['type'] == 'way']
            to = [m['ref'] for m in members if m['role'] == 'to' and m['type'] == 'way']
            via = [m['ref'] for m in members if m['role'] == 'via' and m['type'] == 'node']
            if conditional or len(via) != 1 or not to:
                blocked.update(frm)
            else:
                for way in frm:
                    restrictions[(via[0], way)].append((kind, set(to)))
        for way in self.ways:
            tags = way['tags']
            if way['id'] in blocked or not allowed(tags, mode):
                continue
            flow = direction(tags, mode)
            for a, b in zip(way['nodes'], way['nodes'][1:]):
                if a not in self.nodes or b not in self.nodes:
                    continue
                if not allowed(self.node_tags.get(a, {}), mode, True) or not allowed(self.node_tags.get(b, {}), mode, True):
                    continue
                length = distance(self.nodes[a], self.nodes[b])
                if flow >= 0:
                    graph[a].append((b, length, way['id']))
                if flow <= 0:
                    graph[b].append((a, length, way['id']))
        # Include sink vertices so a destination at the end of a one-way is valid.
        all_nodes = set(graph) | {edge[0] for edges in graph.values() for edge in edges}
        for node in all_nodes:
            lat, lon = self.nodes[node]
            cells[(math.floor(lat * 500), math.floor(lon * 500))].append(node)
        return graph, cells, restrictions

    def nearest(self, point, cells):
        lat, lon = point
        x, y = math.floor(lat * 500), math.floor(lon * 500)
        candidates = [n for dx in range(-2, 3) for dy in range(-2, 3) for n in cells.get((x + dx, y + dy), [])]
        if not candidates:
            raise ValueError('No mapped road near this location. Choose a starting point closer to a road.')
        node = min(candidates, key=lambda n: distance(point, self.nodes[n]))
        gap = distance(point, self.nodes[node])
        if gap > .25:
            raise ValueError('Nearest accessible road is over 250 m away. Use Google Maps for navigation.')
        return node, gap

    def route(self, origin, destination, mode):
        if mode not in SPEEDS:
            raise ValueError('Choose walking, bicycling or driving')
        origin, destination = coordinate(*origin), coordinate(*destination)
        graph, cells, restrictions = self.graph(mode)
        start, start_gap = self.nearest(origin, cells)
        end, end_gap = self.nearest(destination, cells)
        key = (start, end, mode)
        now = time.monotonic()
        with self.lock:
            cached = self.cache.get(key)
        if cached and now - cached[0] < 300:
            base = cached[1]
        else:
            base = self._search(start, end, mode, graph, restrictions)
            with self.lock:
                self.cache[key] = (now, base)
                self.cache.move_to_end(key)
                while len(self.cache) > 100:
                    self.cache.popitem(last=False)
        return {**base, 'start_access_m': round(start_gap * 1000), 'destination_access_m': round(end_gap * 1000),
                'note': 'Road preview only. Time = route distance ÷ speed; no traffic. Unmapped access to/from the road is excluded.'}

    def _search(self, start, end, mode, graph, restrictions):
        initial = (start, None)
        queue, cost, previous = [(0, 0, start, -1)], {initial: 0}, {}
        target = None
        deadline = time.monotonic() + 8
        while queue:
            _, travelled, node, incoming = heapq.heappop(queue)
            state = (node, None if incoming == -1 else incoming)
            if travelled > cost.get(state, math.inf):
                continue
            if node == end:
                target = state
                break
            if time.monotonic() > deadline:
                raise ValueError('Route calculation timed out. Try a closer start or Google Maps.')
            for nxt, length, way in graph.get(node, []):
                prohibited = False
                for kind, exits in restrictions.get(state, []):
                    # Same-way U-turn restrictions require the previous node to distinguish
                    # straight-through traversal. Conservatively disallow that same-way exit.
                    if kind.startswith('no_') and way in exits or kind.startswith('only_') and way not in exits:
                        prohibited = True
                if prohibited:
                    continue
                next_state, total = (nxt, way), travelled + length
                if total < cost.get(next_state, math.inf):
                    cost[next_state], previous[next_state] = total, state
                    heapq.heappush(queue, (total + distance(self.nodes[nxt], self.nodes[end]), total, nxt, way))
        if target is None:
            raise ValueError('No connected route in the local road data for this mode. Google Maps navigation is still available.')
        path = []
        cursor = target
        while True:
            lat, lon = self.nodes[cursor[0]]
            path.append([lon, lat])
            if cursor == initial:
                break
            cursor = previous[cursor]
        path.reverse()
        if len(path) < 2:
            raise ValueError('Start and destination share the same road point; no road segment to preview.')
        km = cost[target]
        return {'geometry': {'type': 'LineString', 'coordinates': path},
                'distance_km': round(km, 3), 'duration_minutes': round(km / SPEEDS[mode] * 60, 1),
                'speed_kmh': SPEEDS[mode], 'mode': mode, 'estimated': True,
                'attribution': '© OpenStreetMap contributors · ODbL-1.0'}
