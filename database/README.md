# Restaurant database

PostgreSQL runs in this project's isolated Docker Compose service. The database
stores real accepted restaurant data; it does not load the application's demo
catalog. The application's map and restaurant browser read this database by
default. The legacy `saved/restaurants.json` file is unchanged.

## Local snapshot — 2026-12-02

The shared [SQL seed](seed/README.md) now contains **470 restaurants and 2,188
branch menu items**, plus separate brand data. It reproduces the active map
catalog without requiring the external release. Collection notes below retain
earlier batch history. Salaya One's five restaurants now belong to Tang Sin;
the Fourth category is labeled The Fourth Salaya only.

These counts describe the maintainer's imported database, not a fresh clone.
The repository contains schema, import tools, demo fixtures and the shared seed; raw release files,
ZIP inputs, collection manifests, credentials and database backups are separate.
`python database/manage.py start` creates an empty database. Obtain the matching
source files before running imports. The default release directory is
`../restaurant-dataset/next-release`; the base importer also accepts `--release`.
ZIP importers expect their review/translation files under the default directory.

- 470 unique mapped restaurant records within 10 km; all eight discovery areas have source-backed coverage (not an exhaustive business census).
- 257 restaurants with branch menus; 259 with any menu including separate brands.
- 233 restaurants with usable exact branch prices; 1,470 exact-price picker variants.
- 2,188 active branch variants: 1,486 listed prices and 702 unknown prices. Listed prices include 15 starting prices and one promotion, excluded from the exact picker.
- 125 separate brand menu rows; 111 displayed across three mapped branches.
- Original ZIP: all 200 restaurants and 880 normalized rows remain preserved, with 266 source-listed and 614 unpriced statuses unchanged.
- Menu fill 05 adds 74 observations to 19 existing restaurants with no previous menus: 57 exact source-listed amounts and 17 null prices. No restaurants added. Guaytiaw Mae is reclassified from Other to campus using explicit location evidence.
- Menu fill 06 adds 275 observations across 59 existing small-menu restaurants: 263 exact source-listed prices and 12 null prices. No restaurant or area changes. After that batch, 141 restaurants had one to five branch menu entries, down from 197.
- Collection 07 adds 91 menus across 18 existing branches, including 66 Italian dishes and eight previously empty branches; 81 exact amounts and ten null prices. No restaurant or area changes.
- Areas: campus/MUIC 23; MLC/SH 32; frontage 21; Tang Sin/dormitories 29; market/station 20; The Fourth 45; Central Salaya 56; Other 244.
- 211 mapped restaurants still lack menus; 140 have one to five branch menu entries. 189 Other-area records need more specific location evidence. 164 ZIP restaurant records and 23 ZIP menu rows remain unmapped. These overlapping counts are not additive restaurant totals.
- Current transaction prices and operation remain unknown. Historical menus retain their source dates, including Guaytiaw Mae's 2011 menu-board transcription. The sole priced MLC/SH stall observation remains historical (35 baht, 2018-01-13); no additional stall menus were established this round.

Current collection report and evidence:
`/Users/blimmy/restaurant-dataset/next-release/collections/2026-12-02-italian-menu-fill-07/README.md`.
The strict release and legacy ZIP reports describe earlier import stages.

The source release is `/Users/blimmy/restaurant-dataset/next-release`.
Its pending restaurants, historical prices, brand-only menus and demo files are
excluded from import. Reimport updates this release's rows atomically, deactivates
withdrawn release rows and preserves other dataset namespaces. It keeps audit
history and original stable IDs. Reviewed ZIP menus use a separate dataset
namespace and survive ordinary release imports. They do not change the strict
release's `data/menu_items.json` or pretend that all pending observations passed.

The ZIP's Tom Yum Goong row recorded 180 baht. The referenced image visibly
prints 330 baht; the imported clear/creamy variants use 330, while the original
180 is preserved in audit history. The historical Affogato price is now imported as recorded, with no current-price claim. No old promotion or brand menu was
silently assigned to a local branch.

## Connection

The local Manage Restaurant dialog reads and edits this same database through
`app/data/restaurant_admin.py`. Its server-side management calls use the local
owner credential; map browsing retains the read-only application login. Neither
credential is sent to the browser. `management.sql`, installed by `manage.py start`,
adds atomic editor operations and private before/after history in
`audit.restaurant_edits`. Missing menu rows are deactivated; deleting a restaurant
hides it without deleting its evidence. Stale forms return a conflict instead of
overwriting newer changes. Future source reimports may replace edited source rows;
their prior state remains in edit history. Legacy JSON endpoints remain separate.

| Setting | Value |
|---|---|
| Host from this Mac | `127.0.0.1` |
| Port | `5433` |
| Database | `what_should_we_eat` |
| Application login | `wswe_app` — read-only catalog access |
| Owner login | `wswe_owner` — setup/import/backup administration |
| Credentials and application URL | `../.env.database` — local, Git-ignored, mode 0600 |
| Compose service | `db` |
| Container | `what-should-we-eat-db-db-1` |
| Storage | Docker named volume `what-should-we-eat-db_restaurant_pgdata` |

The port is bound to localhost. The machine runs the database server, but this
configuration does not expose PostgreSQL directly to the internet or LAN.
The service restarts with Docker and keeps its volume across container restarts.
Docker must be running on the host.

The application is connected through `app/data/postgres_catalog.py`, using the
read-only login and the PostgreSQL client inside Docker. Credentials remain on
the server; they are never sent to browser JavaScript. No Python dependency was
added. The map catalog refreshes on the next request after its two-second cache
expires. After importing more accepted data, reload the browser; restarting
Python is unnecessary.

Start the web app from the project root with `.venv/bin/python -m app.web` and
open `http://localhost:5173`. Leave `MAP_DATA_PATH` unset to use PostgreSQL.
An explicit `MAP_DATA_PATH` remains available for file-based development/tests.
If PostgreSQL is unavailable, the API returns HTTP 503 without loading demo data.
Legacy JSON editing endpoints are unchanged; use the import command below to
update the database-backed map.

## Main data structure

| Table / view | Purpose |
|---|---|
| `parent_locations` | Parent place ID and English name, such as Central Salaya or Lotus Salaya |
| `restaurants` | Restaurant name, optional branch/parent, WGS84 coordinates, position accuracy, computed distance |
| `menu_items` | Dish, optional variant, dish type, cuisine and exact whole-baht price |
| `dish_types`, `cuisines` | Stable lowercase IDs with English display labels |
| `app_restaurants` | Lean restaurant catalog with parent name and nested menu arrays |
| `map_catalog` | Application adapter view with parent ID, source categories and explicit area groups |
| `restaurant_area_assignments` | One audited discovery area per mapped restaurant, separate from original location evidence |
| `audit.*` | Original accepted records, source references and import history; not accessible to the app login |
| `zip_menu_catalog` | All 880 normalized ZIP rows, source scope, original statuses and English translations |
| `zip_restaurants` | All 200 source identities, with explicit canonical mapping where available |
| `brand_menu_items` | Brand-level menu view; not asserted as branch prices or used by the branch picker |
| `audit.zip_snapshots`, `audit.zip_rows` | Unmodified ZIP records, original rights/audit metadata and archive checksum |

The catalog omits contacts, opening schedules, open-now status, vegetarian/halal
flags, building/floor information and licensing metadata. Those fields do not
become additional admission requirements. Source evidence stays in the private
audit schema and source dataset.

Each `app_restaurants` row contains:

```text
id
name
branch_name                 nullable
parent_location             nullable
latitude
longitude
location_accuracy
distance_from_university_km
menu[]
  id
  dish
  variant                   nullable
  dish_type
  cuisine
  price_thb                 nullable when unknown; never zero
  price_status              source_listed for the reviewed ZIP menus
  current_price_status      unknown unless independently established
  checked_at                evidence inspection time, not a price-change date
  source_id
```

Names use source spellings. Unknown parent membership stays null. The two parent
labels use English branch wording present in the accepted provider records;
the OSM source's historical Tesco spelling remains in the source release.

Distance is database-generated with Haversine, Earth radius 6371.0088 km and
campus center `(13.79437473, 100.32180011)`. The unrounded value must be at most
10 km. No PostGIS or external distance API is required. Coordinate changes
recompute the stored distance automatically.

`price_thb` uses an exact numeric column with a whole-baht constraint, so
fractional inputs are rejected instead of rounded. Null remains unknown.
The release importer admits only accepted, exact-price branch menu rows.
The separate ZIP importer admits explicitly reviewed printed price/name pairs,
preserving their `source_listed` status. Neither assigns brand prices to branches.
The app labels menu-listed prices as potentially changed. Sales channel, tax and
publication date remain unknown where the evidence does not establish them.

## Commands

Run from the project root:

```sh
python3 database/manage.py start
python3 database/manage.py import
python3 database/import_zip.py
python3 database/import_zip_bulk.py
python3 database/manage.py status
python3 database/manage.py export
python3 database/manage.py backup
```

`start` creates local random credentials once, starts the service, waits for
health and applies the idempotent schema. Keep the credentials file when
restarting an existing volume; recreating it does not reset the database owner's
password. `export` writes `database/catalog.json`, suitable for an offline map
adapter. It includes active branch menus. The complete normalized ZIP catalog is also
exported to `next-release/zip-import/bulk/menu_items.json`.

`import_zip.py` reads the original real ZIP directly and checks its SHA-256 against
`/Users/blimmy/restaurant-dataset/next-release/zip-import/menu_review.json`.
It archives every original restaurant/menu row and applies only the reviewed
English menu pairs. Identity mappings, image/page hashes and the original price
are retained. It creates a backup before importing and is idempotent. To admit
more ZIP rows, extend the review file after checking the evidence, then rerun it.
Refresh the browser to see additions; no app restart is needed.

An alternate validated release can be imported with:

```sh
python3 database/manage.py import --release /absolute/path/to/next-release
```

Use `python3 database/manage.py stop` to stop the service while keeping data.
Do not remove the named volume to restart or update the database.

For an administrative SQL session:

```sh
docker compose --env-file .env.database -f compose.database.yaml exec db \
  psql -U wswe_owner -d what_should_we_eat
```

Useful queries:

```sql
SELECT id, name, parent_location, distance_from_university_km, menu
FROM public.app_restaurants
ORDER BY distance_from_university_km;

SELECT * FROM public.dish_types;
SELECT * FROM public.cuisines;
```

## Verification and backups

`python3 database/verify.py` checks accepted counts, Haversine distances,
idempotent import, constraints, application authentication/permissions, the
host port, restart persistence, and a backup restored into a temporary
verification database. It restarts only this project's database. Test inserts
are rolled back and the temporary restore database is removed. Results are
saved in `database/verification.json`.

Backups are custom-format PostgreSQL dumps in `database/backups/` with mode 0600.
They are Git-ignored. The verification command demonstrates restoring a dump
into a separate temporary database; it does not overwrite the live database.
Copy backups to another disk as part of the server's backup routine.

No Python dependency was added. Management uses Python's standard library,
Docker Compose and the PostgreSQL client tools inside the official image.

Image and lifecycle references:
[official PostgreSQL image](https://hub.docker.com/_/postgres) and
[Docker health/startup behavior](https://docs.docker.com/compose/how-tos/startup-order/).

## Bulk import policy

The user explicitly requested all existing ZIP menus without further source
checks. `import_zip_bulk.py` imports every row and preserves null prices, original
source statuses and already known corrections. Thai dish names use documented
English translations/transliterations; they are not claimed as official English
merchant spellings. Raw source rows remain intact in audit.

Mapped branch menus enter the existing app. Brand menus have a separate labeled
section with unconfirmed branch availability/prices and are excluded from the
branch price picker. Unmapped source restaurants remain in `zip_restaurants`;
no coordinates are invented. Starting prices are displayed as “From” and excluded
from exact-price filtering. A source-recorded complimentary tea price of zero is
retained only in the complete ZIP catalog; unknown prices remain null.

Run `python3 database/import_zip_bulk.py` again after updating local labels or
mappings. The importer makes a backup and is idempotent. It preserves the earlier
reviewed variants and does not overwrite the source ZIP. Mapping and translation
files are under `next-release/zip-import/bulk/`.

## Additive collections

Use `python3 database/import_collection.py /absolute/path/to/manifest.json` for
reviewed collection batches. It validates names, radius, price/status/scope, actual
inspection dates and supported filters; backs up; then imports atomically into a
separate namespace. It retains the full manifest in `audit.collection_batches`.
Conflicting existing IDs fail rather than overwriting corrections. Explicit
withdrawals only affect the same collection namespace and preserve audit records.

Current canonical ZIP mappings are in the collection's `current_zip_mappings.json`;
the older bulk mapping file is a historical input. Do not rerun a legacy ZIP
import to apply these new collection manifests. All three collection checkpoints
passed repeat-import checks. No schema or UI redesign was required.

## Explicit discovery areas

The eight existing Area choices use `map_catalog.area_groups`. Each mapped
restaurant receives one primary discovery area from source addresses, branch or
parent-place evidence. MLC/SH is separate from general campus/MUIC; Tang Sin and
dormitories are separate from university frontage. Lotus Salaya and The Paseo
Park belong to Other areas within 10 km under the requested eight-group scheme.
Records lacking evidence for a specific neighborhood also use Other with an
explicit uncertainty rationale; proximity alone does not establish membership.

Import a complete assignment manifest with:

```sh
python3 database/import_areas.py /absolute/path/to/area_assignments.json
```

This backs up first, validates complete active-restaurant coverage, applies
assignments atomically and preserves the manifest in `audit.area_assignment_batches`.
Repeated identical imports do not create duplicate assignments or audit batches.
Source restaurant/menu records remain unchanged. The catalog refreshes after two
seconds; reload the browser. Schema setup retains the area column and assignments.
