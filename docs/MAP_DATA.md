# Local restaurant map

Set up PostgreSQL using [the database guide](../database/README.md), then run
`python -m app.web` and open <http://localhost:5173/>. For the bundled demo without
Docker, run `MAP_DATA_PATH=data/map_demo.json python -m app.web` instead.
The map and dish wheel are the home screen; `/map.html` redirects to `/`.
The former standalone picker screen is retired. Its saved data is unchanged.
The map uses one local catalog for its list, markers, menus, filters and random
selection. It does not discover businesses from external services.

The map now includes the original dish wheel and multi-select Cuisine / Dish type
chips. **Spin my matches** selects uniformly from eligible dishes using the
original Python matcher and picker. All selected cuisine/type/budget conditions
must match the same dish. **Surprise me** ignores filters and selects a restaurant
uniformly, then one of its dishes, as on the original screen. Restaurants with no
known priced menu stay browseable but cannot produce a meal result. Closed and
out-of-scope places remain ineligible for both actions.

The wheel reveals dish, restaurant and price before the map zooms to the selected
restaurant. A Surprise result outside active filters gets its own destination
marker; the filtered list/markers are preserved. Changing filters or choosing a
restaurant cancels an unfinished spin. Reduced-motion mode skips the animation.
The two demo stalls provide six explicitly illustrative dishes covering Thai /
Japanese and rice / noodles / drinks / dessert for testing. No real-place menus
are fabricated. Populate each real menu's `cuisine` and `category` with the values
in `app/constants.py` to use the original chips.

## Optional file catalogs

The optional `data/map_demo.json` contains a **small snapshot of 10 real mapped
places** from `restaurant-dataset/next-release/data/restaurants.json`, plus **two
fictional Demo canteen stalls** at a mapped parent food court. Real places have
unknown menus/prices and operating status. Only the two explicitly named demo
stalls have illustrative menus/prices. Coordinates are mapped POIs or approximate
parent coordinates, not surveyed entrances. No sample business is certified open.

The collection agent was still updating its release during implementation. We
copied a small snapshot rather than changing its files. `release_set=review`
records and brand-level menu prices must never become branch-specific offers.

To use a release folder (restaurant and menu files are joined by stable IDs):

```sh
python -m scripts.check_map_data /path/to/next-release/data
MAP_DATA_PATH=/path/to/next-release/data python -m app.web
```

Alternatively:

```sh
MAP_DATA_PATH=/path/to/restaurants.sqlite python -m app.web
# or a single JSON file with embedded menus
MAP_DATA_PATH=/path/to/catalog.json python -m app.web
```

Stop the previous Python process before switching catalog paths. File catalogs
are cached for the process; restart after replacing their contents. PostgreSQL
refreshes on the next request after its two-second cache expires. Keep stable
restaurant IDs between releases. No frontend changes
or geocoding calls are needed. Validate first; fix every rejected row before use.
A changed source schema needs an adapter update, not a UI rewrite.

### Supported collection-agent format

- JSON: `restaurants.json`, optional sibling `menu_items.json` and `sources.csv`.
- SQLite: `map_restaurants` view preferred, otherwise `restaurants` table;
  `ready_menu_items` view preferred, otherwise `menu_items` table. Source URLs
  resolve through `sources(source_id, source_url)` and restaurant `source_ids`.
- Only restaurant `release_set` absent, `map`, or `ready` is accepted. Menus with
  a release flag must be `ready`; brand-scope menus are excluded from branches.
- `display_name`, `restaurant_categories`, `opening_hours_raw`, JSON-encoded array
  columns, and SQLite boolean columns are supported. Optional `image_url` displays a supplied image with lazy loading. The old singular
  `restaurant_category` and embedded app-style `menu` fields also work.
- A menu needs its restaurant ID to join, a name, and a numeric nonnegative
  `price_thb` (or `price`). Missing/invalid or non-exact prices stay null. Unknown-price menus
  do not satisfy a budget filter. Do not use fabricated prices to fill gaps.
- Dietary filters require explicit `vegetarian_available: true` or
  `halal_status: "verified"`. Unverified/unknown source labels do not qualify.

### Minimal single-file example

This shows the schema, **not a real restaurant**. Supply real coordinates and
source-backed values before import. Null coordinates are deliberately rejected.

```json
{
  "schema_version": 1,
  "restaurants": [{
    "restaurant_id": "stable-branch-id",
    "name_th": null,
    "name_en": null,
    "display_name": "REPLACE WITH SOURCE NAME",
    "latitude": null,
    "longitude": null,
    "restaurant_categories": ["noodles"],
    "cuisine_types": ["thai"],
    "area_name": null,
    "inside_university": null,
    "full_address": null,
    "building_name": null,
    "floor": null,
    "parent_location_id": null,
    "location_accuracy": "unknown",
    "location_verification_status": "unknown",
    "business_status": "unknown",
    "opening_hours_raw": null,
    "opening_intervals": null,
    "vegetarian_available": null,
    "halal_status": null,
    "source_urls": [],
    "menu_items": [{
      "menu_item_id": "stable-menu-id",
      "display_name": "REPLACE WITH SOURCE DISH NAME",
      "price_thb": null,
      "cuisine": "thai",
      "category": "noodles",
      "price_scope": "branch",
      "sales_channel": "unknown",
      "source_url": null,
      "verification_status": "unknown"
    }]
  }]
}
```

All coordinates use WGS84, numeric latitude/longitude. The import boundary is
10 km straight-line distance from campus polygon centroid
`13.79437473, 100.32180011` (OSM university boundary way/168814194).
Invalid, reversed, duplicate-ID, out-of-radius and review records are excluded and
reported by the validator. Shared coordinates remain separate restaurants; the
map groups them into one selectable marker. There is no automatic name merging.

`opening_intervals` (or `opening_hours_structured` with the same array shape) is optional, **verified weekly hours in Asia/Bangkok**, with
`day` Monday=0 through Sunday=6, `opens`/`closes` HH:MM. Example Monday 22:00–02:00:
`[{"day":0,"opens":"22:00","closes":"02:00"}]`. The entire list represents a
complete normal week; missing days are closed. `24:00` is allowed as an endpoint.
Overnight intervals are supported. Raw OSM text is displayed but never used to
claim the restaurant is currently open. Holidays and exceptional closures are not
inferred; update the hours/status when known. Closed businesses are ineligible
for map random selection. A business with unknown status is labeled unknown.

## Location and Google Maps

The app requests browser geolocation once on entry and displays the position
only after permission is granted. **Use my location** remains available to retry,
even if the initial prompt was ignored. If permission was blocked, users must
allow it in browser settings before retrying. A blue pin says “You are here”. There is no continuous
location watch or persistent location storage. Denial leaves filtering and spin
usable. Location alone does not activate restaurant highlighting.

**Open in Google Maps** uses the selected restaurant's coordinates, with no
forced travel mode. Google Maps handles any directions/navigation. There is no
route preview, ETA, travel-mode selector, manual route start or routing endpoint.
The old road extract / preparation utility / routing module are retained as
unused development artifacts; the application no longer loads them or requires
`MAP_ROADS_PATH`. No routing service or API key is required.

The OpenFreeMap basemap needs internet. MapLibre JS/CSS is local. Restaurant
information comes from the local catalog. If tiles fail, the list and Google Maps
link remain usable.

## Area groups and marker emphasis

`area_groups` is an optional array of stable IDs. One restaurant can belong to
multiple groups, for example a campus food stall can use `["campus","canteens"]`.
These are the eight user-facing choices, selectable together (OR within areas,
AND with cuisine, dish type, budget and distance):

| ID | Label |
| --- | --- |
| campus | University campus & MUIC |
| canteens | MLC & SH canteens and food stalls |
| entrances | University frontage & entrances |
| tang_sin | Soi Tang Sin & dormitories |
| market_station | Salaya Market & railway station |
| fourth_one | The Fourth Salaya & Salaya One |
| central_salaya | Central Salaya |
| other | Other areas within 10 km |

Explicit catalog assignments take precedence. If absent, Python uses recorded
campus membership and location metadata (area/building/branch), never a guessed
restaurant coordinate or brand-name match. Records without sufficient zone
metadata fall into `other`, with `area_group_source=unassigned_within_radius`;
this is not proof that the location is outside all named neighborhoods. Supply
explicit groups with the real data for accurate neighborhood membership.

Without filters all catalog restaurant locations are visible as neutral gray
pins with category marks and zoom-appropriate names. Any active
filter highlights only matching records. Clearing filters restores neutral pins.
A clicked/spun result is separately emphasized and the camera zooms to it, even
when Surprise chooses outside the active filters. GPS permission and map view
controls do not count as filters. The former campus/area dropdowns and dietary /
open-now filter options are absent from the UI.

## Implementation and checks

- `app/map/catalog.py`: local adapter, joins, validation and review exclusion.
- `app/map/service.py`: shared filtering, random, details and navigation links.
- `app/map/areas.py`: eight stable area groups and source-based assignment.
- `app/web.py`: thin `/api/map/*` adapter.
- `web/index.html`, `map.css`, `map.js`: integrated responsive map view.
- `tests/test_map.py`: coordinate validation, data joins, review isolation,
  filters/random, shared locations, hours, route legality and Google URLs.

Run `python -m pytest -q`. The UI debounces input and aborts outdated searches,
selection and wheel animations. Map
initializes once, markers use clustered GeoJSON layers; list renders batches of
100. Filtering, area membership, highlight eligibility and random choice are in Python. Sample collection is a
scaffold, not a comprehensive or fully verified Salaya directory. The old picker Python use cases remain available for compatibility; the home
screen uses the map catalog and original dish-selection rules.
