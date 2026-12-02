# Map sample and roads: provenance and attribution

Snapshot date: 2026-12-02. Restaurant snapshot came from the locally collected
`restaurant-dataset/next-release/data/restaurants.json` map-ready subset. Each real
record preserves source URLs, evidence IDs, verification status and timestamps.
The ten records are OSM POIs, approximate locations, with unknown operating status.
No real menu/prices are inferred. Two `demo-canteen-stall-*` records are fictional
examples at the mapped parent food court node/3647259491; the parent coordinate is
approximate for these examples. Their menu and prices are demonstration fixtures.

Roads were prepared from the locally collected OSM map API extracts in
`restaurant-dataset/raw/osm_all.json` using `scripts/prepare_road_data.py`. The file
contains 247,595 road nodes, 54,677 highway ways and 122 turn restriction relations.
`salaya_roads.json.gz` stores source attribution, bounds and preparation time. OSM
roads may be incomplete or out of date; this is a preview, not navigation data.

Campus center: centroid of [Mahidol boundary way/168814194](https://www.openstreetmap.org/way/168814194),
13.79437473, 100.32180011, checked against the collection's university campus map.

© OpenStreetMap contributors. OSM data and this derived database are available
under the [Open Database License 1.0](https://www.openstreetmap.org/copyright).
Full license: `licenses/ODbL-1.0.txt`. Keep attribution and comply with database
share-alike requirements when redistributing. The demo annotations/menus are
original illustrative fixtures and can be reused under CC0-1.0.

Basemap: [OpenFreeMap](https://openfreemap.org/quick_start/), with OpenMapTiles and
OpenStreetMap attribution retained in the map. MapLibre GL JS 5.15.0 is vendored
under BSD-3-Clause; see `web/vendor/MapLibre-LICENSE.txt` (including third-party
notices). No tile archive is redistributed with the app.
