# Implementation plan

## Maximum budget only — 2026-12-03

Remove the minimum-budget control from the home page and its outgoing filter
payload. Give the remaining maximum-budget field the full available width.
Keep inclusive maximum-price matching and optional empty budget; update the
user-facing behavior documentation as requested. Verify filtering, spin, reset,
invalid input and mobile/desktop layout, then run pytest.

## Database restaurant management (2026-12-02)
Connect Manage Restaurant to the map database. Add/edit restaurant location,
area and branch menus; keep stable IDs, price qualifiers and edit history. Delete
by deactivating records. Reject stale edits and refresh map/totals after saving.
Verify writes against an isolated test database before enabling the live adapter.
Search saved restaurants by name/branch. Add seven geographic camera destinations
and floating area labels; keep camera navigation independent of restaurant filters.

## Spinny decorations (2026-12-02)
Use the supplied transparent mascots beside the sidebar heading, in empty results
and on the chosen meal card. Match poses to existing UI states, retain the wheel
and controls, and verify desktop/mobile layout and reduced-motion behaviour.

## Publish active restaurant data (2026-12-02)
Share a credential-free, restorable SQL snapshot of 470 restaurants and 2,097
branch menus. Move Salaya One's five restaurants to Tang Sin, keep source/price
qualifiers, and verify clean-database import, repeat imports and catalog equality.

## 2026-12-02 — Header catalog totals
Show the active catalog's restaurant and branch menu totals beside the site
title. Count all branch menu items in Python, including unknown prices, independently
of picker eligibility and filters. Reuse bootstrap, preserve the existing visual
style, wrap the summary below the title on mobile, and show loading/unavailable
states without presenting missing data as zero. Run existing pytest and verify
live totals and desktop/mobile rendering.

## First workflow
A user adds a few restaurants, closes and reopens the app, chooses filters (price and food type), presses Choose, and sees one restaurant that matches all the filters — or a clear "no match" message.

## Steps
1. Project setup: folders, `requirements.txt`, pytest working. Check: `pytest` runs. (Krittithee)
2. Sample list in `app/sample/restaurants.py`, including noodles 50, noodles 60, rice 45. (Krittithee)
3. `filter_restaurants` + tests for the strict price rule, no match, one match and combined filters. Check: `pytest tests/test_filter.py`. (Krittithee, Third member (test))
4. `pick_restaurant` + tests using fixed random numbers and an empty list. Check: `pytest tests/test_pick.py`. (Krittithee, Third member (test))
5. `validate_restaurant` + tests for good and rejected input. Check: `pytest tests/test_validate.py`. (Third member)
6. Storage: load/save/add/update/delete with a JSON file + tests for reopen, rejected input and damaged files. Check: `pytest tests/test_storage.py`. (Third member)
7. Basic screens calling these functions, result shown as text. Check: manual walkthrough in EVIDENCE.md. (Frontend member)
8. Animation that lands on the picked restaurant; user feedback session; fixes. (Frontend member, reviewed by Krittithee)

## Plan review
- 2026-12-02 — Add six individually named, source-backed Salaya-area
  restaurants with sequential IDs r201–r206. Exclude generic campus food
  facilities and candidates without a verified menu because the sample-data
  contract requires at least one dish. Support Italian cuisine, update
  sample-data expectations and documentation, and verify with pytest.
- Price range: replace the slider with optional minimum/maximum numeric inputs.
  Validate in Python, update matches on input, require max > min when both
  are present, and disable filtered spin until validation succeeds.
- 2026-12-01 — Scope changed to web-only. Remove the tkinter desktop entry
  point and desktop UI modules, keep the Python web adapter and shared
  application logic, and move presentation helpers out of the desktop UI
  package. Verify with the full pytest suite and HTTP smoke checks.
- 2026-11-26 — Confirmed Step 7 as the current scope. The frontend will use
  Python's built-in `tkinter`, call the existing filter and pick functions, and
  leave all behaviour rules and logic modules unchanged. The first screen will
  support choosing price, cuisine and category filters, browsing the matching
  restaurants, and showing a randomly picked restaurant with its matching
  dishes.

## Progress and revisions
- 2026-12-01 — Web-only revision complete: removed the tkinter desktop entry
  point and modules, moved shared presentation helpers to
  `app/presentation.py`, and verified the web server and test suite.
- 2026-12-01 — Refactored web use cases into `app/logic/web.py`; the HTTP
  adapter now only coordinates requests and persistence, while browser
  JavaScript is limited to DOM updates, API calls and animation.
- 2026-11-26 — Picker UI complete: added the price slider, multi-select filters,
  filtered/surprise actions and dish-wheel animation without changing logic.
- 2026-11-26 — Web runtime complete: the Python adapter calls the existing
  filter/pick functions; JavaScript handles only DOM updates and animation.
- 2026-11-26 — Visual revision complete: finalized white primary surfaces, a
  gray slider, pink/yellow action buttons and native scrolling.
- 2026-11-26 — Tests revision due to a new better sample data. Changed one rule about the invalid price of 0 in `README.md` as we now accept price of 0 as a valid one.
- 2026-11-26 — 4 tests are created, checked, polished, re-checked, and confirmed: `test_filter.py`, `test_pick.py`, `test_validate.py`, and `test_storage.py`. (`test_sample_restaurants.py` and `EVIDENCE.md` have been updated for the new sample data and tests).

## 2026-12-02 — Local 3D restaurant explorer

User-authorized scope: a working map scaffold with replaceable sample data;
Python owns filtering, random choice, local road routing and distance-based ETA.
Keep the existing picker/manage workflow. Add an integrated Explore map page,
MapLibre/OpenFreeMap 3D buildings, location/manual origin, synchronized map/list,
travel modes, and Google Maps handoff. Bundle an attributed OSM road extract;
no paid APIs, accounts, keys, or routing-service dependency. Label all demo menus.
Document JSON/SQLite adapters and routing limitations; verify Python and browser
flows, mobile layout, stale-request cancellation, and unavailable-resource states.

## 2026-12-02 — Bring the dish wheel into the map
Restore the original multi-select Cuisine / Dish type chips and Spin my matches /
Surprise me actions in the map sidebar. Reuse Python dish matching and selection:
Spin uniformly selects a matching dish; Surprise selects a restaurant then dish
from the full eligible catalog, ignoring filters. Animate the wheel, reveal the
meal, then select/highlight and zoom to its restaurant. Preserve the map design,
route previews, and unknown-data safeguards. Test single-dish eligibility,
surprise distribution, stale animation cancellation and desktop/mobile flows.

## 2026-12-02 — Emphasize random discovery
Remove the map sidebar restaurant/dish search field as requested. Keep the
existing budget, Cuisine, Dish type and random actions. Verify the served page
and run the required existing tests.

## 2026-12-02 — Consistent extra filters and clear route start
Use a numeric distance input and the existing chip styling for campus, area and
verified options. Preserve filter payloads and reset behavior. Make the route
start requirement explicit and offer current location directly in the starting
point panel, without requesting GPS until the user clicks.

Remove the requested dataset banner and Filters toggle. Keep filters visible at
all viewport sizes; retain demo identification on actual demo meal results.

## 2026-12-02 — Location pin and filter-driven emphasis
User replaces route previews with current-location display and a direct Google
Maps handoff. Remove route/mode/manual-start UI and route endpoint from the app.
Keep the 3D map and wheel. Python reports whether any real filter is active;
unfiltered restaurants are muted, filtered matches are prominent, and a selected
or spun restaurant gets a distinct highlight and camera zoom. Location alone is
not a filter. Preserve the extra-filter styling and requested banner removals.

Replace campus/neighborhood with the eight requested multi-select area groups.
Remove open-now, vegetarian and halal filter controls. Area membership comes
from explicit catalog assignments or existing location metadata; unassigned
records within the validated radius use the documented other-area fallback.

## 2026-12-02 — Map becomes home
Serve the map/wheel UI at `/`. Retire the old picker page; redirect the previous
map URL to home. Header contains only What Should We Eat?; remove navigation,
monogram, tagline and theme button. Verify root and old map URL.

## 2026-12-02 — English interface copy
Translate the area heading, eight area choices and user-location label into
English. Preserve stable area IDs, Thai source matching and restaurant/menu names.

## 2026-12-02 — Visible restaurant locations before filtering
Keep all unfiltered catalog points visible with readable neutral pins, category
marks and zoom-appropriate labels. Reserve accent colors/larger pins for matches
after a filter is selected. Reset restores all neutral locations.

## 2026-12-02 — Clean restaurant details
Remove Source/View menu actions and unknown-data placeholders. List all supplied
restaurant menus directly with known prices. Hide the empty menu section; keep
source attribution in data and map attribution intact.

## 2026-12-02 — Request location on entry
Request browser geolocation once after initializing the home page. Keep Use my
location enabled while permission is pending and after denial/error for retries.
Ignore superseded callbacks; no continuous tracking or blocking the picker.

## 2026-12-02 — Docker restaurant database
Add an isolated PostgreSQL Docker Compose service with persistent storage and a localhost port. Keep application logic and saved/restaurants.json unchanged. Import only the accepted real-release map restaurants and accepted branch menus; never seed from map_demo.json or sample menus. Provide normalized parent locations, restaurants, menu items, the requested cuisine/dish-type values, a lean application view and a database-computed campus distance. Keep source provenance internal. Add standard-library management commands for setup, idempotent imports, status and backups. Verify database constraints, authenticated access, restart persistence, backup restoration and the existing Python suite.

## 2026-12-02 — App identity icon
Create an original compact plate/question-mark SVG in the existing rose palette.
Place it directly before the title as requested; reuse it as the browser icon
and export a touch icon. Check small-size legibility and mobile title fit.

## 2026-12-02 — Softer icon and location-centered reset
Refine the icon into a pastel meal wheel on a plate. Reset view centers the
current user position when available, otherwise the verified campus center,
and clears previous camera padding.

## 2026-12-02 — Connect the map to the Docker database
User explicitly authorizes connecting the existing application now and adding data later. Read the PostgreSQL catalog through the read-only application role using psql in the local Docker container, retaining the repository's dependency-free Python runtime. Auto-select the configured project database when no explicit file catalog is selected; refresh the server catalog on a short cache interval and never fall back to demo data on database failure. Preserve the existing filter/pick contracts. Display parent place names, clear missing-menu states and campus-center distance. Keep audit/contact/floor fields out of the lean database UI. Verify the database-backed API, empty-menu behavior, refresh and failure handling, then restart this project's local web server.

### Restore the user's real ZIP catalog
Use the explicitly requested v1.11-real ZIP as a preserved database source.
Archive all original rows privately, keep existing verified coordinate mappings,
and activate only reviewed English menu/price pairs linked to the correct local
restaurant. Preserve source_listed status, unknown current price/date/channel,
and the original ZIP price in audit history when correcting transcription errors.
Do not turn the 266 legacy price rows into a claim of current verification.

### Bulk ZIP menus at the user's explicit request
Import every existing ZIP menu without further web/source verification. Retain
source-listed/unpriced status and known corrections; do not fabricate prices.
Keep a complete English normalized ZIP menu catalog with original rows in audit.
Expose menus through existing mapped identities; store brand scope explicitly
and keep unmatched restaurants separate without inventing coordinates. Translate
Thai dish labels as translations, not official English merchant names.

### 2026-12-02 — Broader restaurant and menu collection
Collect in parallel by Central/Lotus, campus/frontage and neighboring areas at the user's request. Reuse saved evidence and stable IDs; link additional ZIP identities without rechecking their menus. Import only source-backed, deduplicated restaurants within 10 km and factual branch menus through a separate collection namespace. Preserve raw evidence, translations, channel/scope and price qualifiers. Back up before each atomic import, retain original datasets, and verify counts, constraints, repeat-import behavior and live filtering/picking.

### 2026-12-02 — Expansion collection 02
Continue from 289 mapped restaurants using three parallel geographic collectors and a root review/import pass. Prioritize menu and exact-price coverage for distinct restaurants, including existing empty records. Reuse saved evidence, preserve prior datasets and known holds, and import reviewed checkpoints into collection-2026-12-02-expansion-02 after backup. Check duplicates, scope/radius, actual inspection dates, null prices and provenance. Verify repeat imports and live browser filtering/picking.

### 2026-12-02 — Explicit area classification
Classify every mapped restaurant into the eight user-requested discovery areas using source location evidence. Add explicit database area assignments, preserve source records and menu evidence, and verify each area filter and picker through the live app.

### 2026-12-02 — Complete area coverage
Fill all eight requested area categories, prioritizing the empty MLC/SH and Salaya Market/railway station groups. Parallel collectors cover canteens, market/station and existing Other-area refinements. Root reviews identities, adds menu coverage across areas, backs up and imports separate expansion-03 collections and complete area assignments.

### 2026-12-02 — Expansion 04
Expansion 04: prioritize menu and price coverage for previously empty restaurants across campus/canteens, market/station, Tang Sin/frontage and mall branches. Reuse saved evidence, retain stable IDs and source statuses, and import reviewed checkpoints after backup. Preserve all prior datasets and explicit areas.

### 2026-12-02 — Existing restaurant menu fill 05
Fill existing mapped restaurant menus using saved evidence and parallel collectors. No new restaurant identities. Prioritize distinct empty branches, preserve original ZIP and all previous rows, back up before additive menu-only import under collection-2026-12-02-menu-fill-05.

## Restore Manage Restaurant from Git (2026-12-02)

Restore the original saved-list dialog from commit d239e55 beside the top catalog totals. Reuse the existing add-menu-row and two-click delete presentation logic in an isolated browser module. Keep Python validation and JSON saved-list storage unchanged. Scope styling to the dialog and header action. Verify with pytest and browser checks using temporary saved-list storage for mutations.

### Existing small-menu fill06
Menu fill06: add source-backed dishes only to existing restaurants with small menus, starting at1–5branch entries. Preserve all existing identities, menu observations and areas. Reuse saved merchant evidence, distribute additions, back up and import a separate menu-only batch. No UI changes.

### Merge teammate login and publish (2026-12-02)
Preserve the teammate's account flow alongside database management, catalog totals,
area controls and Spinny. Install both account and management schemas; support
Italian in database imports and presentation. Verify authentication and restoration
against an isolated PostgreSQL database, then commit as `merge conflict` and push
main as explicitly requested.

### Italian menu fill 07

Collect real additional Italian dishes for existing restaurants, prioritizing small menus. Reuse saved branch evidence before fresh public search; avoid concentrating additions in Anya. Preserve IDs, original rows, areas and ZIP statuses. Use supported western cuisine; no schema or UI change. Separate Thai/Japanese fusion from Italian preparations. Back up and import a separate additive batch, then verify the live app.

Scope update: also fill previously menu-empty branches. Current repository already supports Italian and publishes a sanitized SQL seed; use Italian for appropriate new dishes, preserve current area assignments, refresh the shared seed and verify clean-database replay before the user-authorized commit/push.

### Settings dropdown

Use an accessible gear icon beside the current account/login position. Place existing 3D and Show labels actions in a dropdown as on/off switches, with Logout last for authenticated users. Guests retain Log in in its current position next to the gear. Preserve existing map/auth logic and appearance. Support keyboard focus, Escape and outside-click dismissal; test desktop/mobile and guest/auth states.

### Smaller Settings text

Reduce Settings dropdown action text from 14px to 13px, including an explicit matching Logout size. Keep existing controls and touch targets. Verify computed text sizes and mobile/desktop layout, then run pytest and push the focused change.

### Settings location retry — 2026-12-03

Add a guest-accessible Use my location action beneath the existing Settings switches. Reuse the map's geolocation handler, close the panel with focus returned to its trigger, and show pending/error feedback. Explain browser permission recovery when denied. Preserve area navigation, account links and Logout order. Verify success, denial, retry, stale callbacks, mobile layout and pytest before pushing. Sync the latest main first and apply its report schema after backup so the running app matches the pulled code.

Scope addition: use the existing transparent Spinny default PNG as the browser favicon on the map, login and My reviews pages, as requested. Preserve the header logo and original icon files. Verify icon URLs, dimensions and served image content without generating a replacement mascot.

### Move restaurant management into Settings — 2026-12-03

Move the existing Manage Restaurant trigger beneath Use my location in Settings, retaining its ID and existing dialog logic. Close Settings and return focus to its gear before opening the modal, so modal dismissal restores focus to a visible control. Keep Logout last. Check desktop/mobile guest and signed-in layouts, keyboard/modal dismissal, existing actions and pytest; then push.

## 2026-12-03 — Prepare personal repository for Vercel

User selected a production deployment and authorized psycopg. Add a Vercel HTTP entrypoint, direct PostgreSQL transport, database-backed sessions and login throttling, and authenticated cloud restaurant management. Preserve Docker/local workflows and existing filter/pick rules. Provide an idempotent, manually run cloud schema/seed setup and deployment instructions. Validate against an isolated temporary PostgreSQL database, run the existing suite and new cloud integration checks, and push only to blimmy/What-Should-We-Eat. The user performs deployment; no hosting resources are provisioned.

## 2026-12-03 — Sync upstream into personal repository

Merge upstream main through d4bee1a (three commits) into blimmy/main, preserving
the Vercel entrypoint, hosted PostgreSQL transport, persistent sessions and admin
authorization. Resolve the HTTP login-check conflict by retaining both local
login requirements and hosted administrator checks. Reconcile management button
visibility with the server capability so a signed-in non-admin is not shown the
cloud editor. Run pytest including existing disposable-database integration
checks, JavaScript syntax checks and account visibility checks; record observed
results and push only to blimmy/What-Should-We-Eat.

## 2026-12-03 — Neon and Vercel deployment

Use the requested Neon organization/project and production branch. Preserve the
Python HTTP adapter, psycopg driver and existing account/review implementation.
Use pooled DATABASE_URL for the app and DATABASE_URL_UNPOOLED for schema/seed
setup. Add npm build/start/setup commands with local dotenv loading, retaining
platform environment precedence and keeping secrets outside Git and web assets.
Validate schema/seed on an isolated Neon branch before production setup; run
pytest and HTTP account/review/catalog checks. Configure the existing Vercel
project, deploy production as requested, and verify its public endpoints.

Deployment verification found Vercel appending the rewrite capture as a query
parameter. Normalize POST routes to the URL path and cover query-bearing map,
auth and management requests. Add the requested blim.in.th domain to the
existing Vercel project; DNS delegation must be changed in the user's THNIC
account to the exact Vercel nameservers before HTTPS can be verified.

### Remove Settings location action — 2026-12-03
Remove the requested Use my location button and its event bindings. Keep location access in the area dropdown and update location feedback to point there. Verify Settings, area navigation and pytest.

### Synchronize repositories and redeploy — 2026-12-03
Merge upstream login-only management/voting and location-button removal with hosted PostgreSQL, persistent sessions and Vercel routing. Use the five-vote workflow for every signed-in account in local and hosted modes. Add voting schema to cloud setup, test on an isolated database, preserve production data, push the same merge to both main branches and redeploy blim.in.th.
