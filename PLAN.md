# Implementation plan

## Review form placement — 4 December 2026

Move the review form below the existing review list, as requested by the user.
Keep the Reviews heading and aggregate rating above the list. Change the DOM
order so reading and keyboard order agree, add spacing above the form, and
refresh the review asset versions. Verify the layout and run pytest.

This file explains the original plan and how it changed. Older steps describe
what we intended at that time. [EVIDENCE.md](EVIDENCE.md) records the checks and
results; a planned check here is not a claim that it passed.

## Current direction

The app helps users choose food from a saved restaurant catalog. They can set
food, area and budget filters, view matching restaurants on the map, and pick
a meal. Signed-in users can propose restaurant changes and vote on them.

- Python owns filtering, selection, validation and database operations.
  Browser JavaScript calls the API, displays results and runs the animations.
- The latest budget UI has only an optional maximum. A maximum of 60 includes
  a dish priced at 60. Empty/reset removes that limit; negative input is invalid.
- Map pins and the restaurant list use the same matching response. Google Maps
  handles directions after the user chooses a destination.
- PostgreSQL stores the catalog and account-related data. The hosted version
  uses Neon for the database and Vercel for the website and Python API.
- Restaurant add/edit/delete/restore actions are proposals. Five distinct
  signed-in users must vote before a change is applied. Deletion hides the
  restaurant so its saved data can be restored. (ADDED Post-presentation: Proposal 
  is hard limited to 1 per restaurant by blocking further proposal when a proposal has been made. Any current remaining multiple proposals (or unexpected edge cases) keep the
  current "not used — has changed" behavior. Finally, each proposal has 7-day duration limit started when the proposal is made.
  The current proposals made before this change will obtain full 7-day duration regardless of the actual time they were made. 
  When the duration runs out, `0 day left`, the proposal is discarded and shown result as "not used — 7-day duration limit reached").

The sections below explain how we reached this scope. Old desktop, route
preview, admin-only editing and two-field budget plans have been replaced.

## 1. First version: add, filter and pick

The first workflow was simple: add restaurants, close and reopen the app,
choose price/food filters, and press Choose. Show a matching restaurant or a
clear message when none match.

### Original work split

The original numbered steps are kept as written, including Napat's edits.
References to a strict price rule belong to that early plan; the latest
maximum-budget rule is explained above.

1. Project setup: folders, `requirements.txt`, pytest working. Check: `pytest` runs. (Krittithee)
2. Sample list in `app/sample/restaurants.py`, including noodles 50, noodles 60, rice 45. (Krittithee)
3. `filter_restaurants` + tests for the strict price rule, no match, one match and combined filters. Check: `pytest tests/test_filter.py`. (Krittithee, Third member (test))
4. `pick_restaurant` + tests using fixed random numbers and an empty list. Check: `pytest tests/test_pick.py`. (Krittithee, Third member (test))
5. `validate_restaurant` + tests for good and rejected input. Check: `pytest tests/test_validate.py`. (Third member)
6. Storage: load/save/add/update/delete with a JSON file + tests for reopen, rejected input and damaged files. Check: `pytest tests/test_storage.py`. (Third member)
7. Basic screens calling these functions, result shown as text. Check: manual walkthrough in EVIDENCE.md. (Frontend member)
8. Animation that lands on the picked restaurant; user feedback session; fixes. (Frontend member, reviewed by Krittithee)

### 26 November: interface and test work

Step 7 first used Python's built-in `tkinter`. It called the existing filter
and pick functions without changing their rules. The screen offered price,
cuisine and category filters, a list of matches and a random choice with its
matching dishes.

The recorded UI work added a price slider, multi-select filters, filtered and
surprise actions, and a dish wheel. The web version called the same Python
functions; JavaScript handled display and animation. The visual revision used
white surfaces, a gray slider, pink/yellow action buttons and native scrolling.

Napat's test revision notes are kept as written:

- 2026-11-26 — Tests revision due to a new better sample data. Changed one rule about the invalid price of 0 in `README.md` as we now accept price of 0 as a valid one.
- 2026-11-26 — 4 tests are created, checked, polished, re-checked, and confirmed: `test_filter.py`, `test_pick.py`, `test_validate.py`, and `test_storage.py`. (`test_sample_restaurants.py` and `EVIDENCE.md` have been updated for the new sample data and tests).

### 1 December: web-only application

Remove the tkinter entry point and desktop UI modules. Keep the shared Python
rules and move presentation helpers to `app/presentation.py`. Put web use cases
in `app/logic/web.py`; keep `app/web.py` focused on HTTP requests and persistence.
JavaScript should handle API calls, page updates and animation.

The progress record says this revision was completed and checked with the full
pytest suite and basic HTTP requests.

### Early budget revision

Replace the slider with optional minimum and maximum numeric fields. Validate
in Python, update matches while typing, require max > min when both are filled,
and disable filtered spin until the input is valid. This two-field design was
later replaced by maximum budget only.

## 2. Map, meal wheel and directions — 2 December

### Original map plan

Build a working map with replaceable sample data. Keep the existing picker and
management workflow. Use MapLibre/OpenFreeMap for the map and 3D buildings.
Python would handle matching, random choice, local road routing and estimated
travel time. Include current location, a manual starting point, travel modes,
matching map/list results and a Google Maps link.

The original plan used an attributed OpenStreetMap road extract without paid
routing APIs, accounts or API keys. Label demo menus and explain the JSON/SQLite
adapters and routing limits. Check Python and browser flows, mobile layout,
old-request handling and missing map/data resources.

### Bring the wheel into the map

Keep the original Cuisine and Dish type chips, Spin my matches and Surprise me.
Use Python for meal selection. Spin chooses from matching dishes; Surprise
chooses a restaurant and then a dish from the eligible catalog, ignoring filters.
Animate the wheel, show the meal, and highlight and zoom to its restaurant.

At this stage, check that all chosen conditions apply to one dish, the two
selection modes follow their intended rules, old animations cannot replace new
results, and desktop/mobile flows work. The later shared picker update adds
nearest-branch selection and includes unpriced dishes when no budget is set.

### Simplify discovery and directions

Remove the restaurant/dish search box from the map sidebar to emphasize random
discovery. Keep budget, Cuisine, Dish type and the two random actions. A numeric
distance input and matching chip styles were planned for extra filters. The
first route design also explained the starting point and requested GPS only
when clicked.

The scope then changed: remove route previews, travel-mode/manual-start controls
and the route endpoint. Show the user's location and send the selected shop's
coordinates to Google Maps for directions. Keep the 3D map and wheel.

Python reports whether a real filter is active. With no filters, show all
catalog points in neutral colors with readable labels. After filtering, make
matches more visible. A selected or spun restaurant gets its own highlight and
camera zoom. Location alone does not activate the filter highlight; reset brings
back the neutral view.

### Areas, home page and details

- Replace campus/neighborhood controls with eight multi-select area groups.
  Remove open-now, vegetarian and halal controls. Use explicit area assignments
  or saved location information; use the documented Other group for unassigned
  records inside the checked radius.
- Keep filters visible on every screen size. Remove the dataset banner and
  Filters toggle, but keep demo labels on actual demo meal results.
- Serve the map and wheel at `/`; redirect the old map URL there and retire the
  old picker page. At this stage the header kept the title and removed old
  navigation, monogram, tagline and theme button.
- Use English for area labels and the user's location label. Keep stable area
  IDs, Thai source matching and restaurant/menu names unchanged.
- Show supplied menus directly in restaurant details, with known prices. Hide
  an empty menu section and remove Source/View menu actions and unknown-data
  placeholders. Keep source records and map attribution.

### Location, icon and header totals

Request location once when the home page initializes. Let users retry after
pending, denied or failed requests. Ignore older callbacks; do not track
continuously or block the picker. Reset view should use the current location
when known, otherwise the checked campus center, and clear old camera padding.

The first identity icon was a compact plate/question-mark SVG in the rose
palette. It was later softened into a pastel meal wheel on a plate. Place it
before the title, reuse it for browser/touch icons, and check small-screen fit.

Show restaurant and branch-menu totals beside the title using Python bootstrap
data. The original total counted every branch menu, including unknown prices,
separately from filter/picker eligibility. Wrap totals below the title on mobile
and show loading/unavailable states instead of a false zero. Check the API,
actual totals and desktop/mobile layout. Later teammate changes add unique
restaurant/dish totals; the earlier branch counts remain part of the history.

## 3. Data storage and collection — 2 December

### PostgreSQL and application connection

Add a separate PostgreSQL Docker Compose service with persistent storage and a
localhost port. Initially keep `saved/restaurants.json` and existing rules
unchanged. Import accepted real restaurant/branch-menu data, never demo menus.
Separate parent locations, restaurants, menus, cuisines and dish types. Provide
a simple database view for the app and a database-calculated campus distance.
Keep source evidence separately for checking where data came from.

Add setup, import, status and backup commands. Check constraints, authenticated
access, data after restart, restored backups and the existing Python tests.

The next step connects the map to PostgreSQL through `psql` in the local Docker
container with a read-only application role. Auto-select that database when no
file catalog is selected, refresh the catalog after a short cache interval,
and do not silently use demo data if the database fails. Keep existing API
contracts, parent place names, empty-menu messages and campus-center distance.
Keep audit/contact/floor details out of the main UI. Check database-backed reads,
refresh and failures, then restart this project's local server.

### Original ZIP data

Preserve the requested v1.11-real ZIP and its original rows privately. Keep
verified coordinate mappings. Initially activate only reviewed English
menu/price pairs linked to the correct local restaurant. Retain `source_listed`
status and unknown current price/date/channel. Keep original ZIP prices in
history when correcting transcription errors; the 266 legacy price rows are
not proof of current prices.

The user later requested importing all existing ZIP menus without another
source check. Keep source-listed/unpriced labels and known corrections. Store
English translations with the original rows; do not call translated dish names
official merchant names. Link menus to mapped identities, label brand-wide data,
and keep unmatched restaurants separate without inventing coordinates.

### Sample restaurants: original teammate note

This is Napat's original plan for the small sample dataset. It is separate from
the larger map catalog collection below and is kept as written:

- 2026-12-02 — Add six individually named, source-backed Salaya-area
  restaurants with sequential IDs r201–r206. Exclude generic campus food
  facilities and candidates without a verified menu because the sample-data
  contract requires at least one dish. Support Italian cuisine, update
  sample-data expectations and documentation, and verify with pytest.

### Map catalog collection stages

Each stage uses source evidence, stable IDs and backups. Keep existing rows,
price qualifications, translations and source dates. Check duplicates, correct
restaurant links, the 10 km radius, repeat imports and live filters/picking.
Separate collectors were part of the historical collection plan; this section
records that work rather than starting a new collection.

| Stage | Planned work |
|---|---|
| Broader collection | Cover Central/Lotus, campus/frontage and nearby areas. Reuse saved evidence and add ZIP identity links without rechecking their menus. Import reviewed restaurants and real branch menus in a separate collection namespace. |
| Expansion 02 | Continue from 289 mapped restaurants. Three geographic collectors prioritize menus and exact prices for distinct restaurants, including empty records. Keep earlier datasets and held-back data; import reviewed checkpoints as `collection-2026-12-02-expansion-02`. Check actual inspection dates and null prices. |
| Explicit areas | Assign every mapped restaurant to the requested areas using location evidence. Preserve source/menu records and check each area filter and picker. |
| Expansion 03 | Fill all eight areas, especially MLC/SH and Salaya Market/railway station. Review canteens, market/station and Other-area assignments; import separate expansion-03 collections and complete area assignments. |
| Expansion 04 | Add menu/price coverage to empty restaurants across campus/canteens, market/station, Tang Sin/frontage and malls. Keep earlier datasets and explicit areas. |
| Menu fill 05 | Add menus to existing empty branches only. Keep all identities, ZIP rows and prior observations; import a separate `collection-2026-12-02-menu-fill-05` batch after backup. |
| Small-menu fill06 | Add source-backed dishes to existing restaurants with only 1–5 menu entries. Spread additions across restaurants, preserve areas and earlier observations, and make no UI changes. |
| Italian menu fill 07 | Add Italian dishes to existing small-menu branches, then also empty branches. Reuse branch evidence before public search; avoid concentrating additions in Anya. Keep Thai/Japanese fusion separate from Italian dishes. |

The first Italian fill plan used the supported western category and required
no schema/UI change. The updated scope used the repository's existing Italian
support and refreshed the shareable SQL seed. Preserve IDs, areas, original ZIP
status and earlier rows; check a clean database import and the live app before
the publication authorized at that stage.

### Share the catalog

The first publication target was a restorable SQL snapshot of 470 restaurants
and 2,097 branch menus, without credentials. Move Salaya One's five restaurants
to Tang Sin and retain source/price qualifications. Check a clean import,
repeat imports and catalog equality. Later menu additions raised the shared
branch-menu total to 2,188; those results are in EVIDENCE.md.

## 4. Restaurant management and Spinny — 2 December

First restore the saved-list dialog from `d239e55` beside the header totals.
Reuse its add-menu-row and two-click delete UI in a separate browser module.
Keep Python validation and JSON storage unchanged at that step. Check with
pytest and temporary saved-list data for any test writes.

Then connect Manage Restaurant to PostgreSQL. Search by restaurant/branch name;
edit coordinates, area and branch menus. Keep stable menu IDs, price details and
edit history. Delete by setting the record inactive, reject stale edits and
refresh map/totals after saving. Test writes in an isolated database before
using the live connection. Add seven camera destinations and floating area
labels; changing the camera area must not change restaurant filters.

Use the supplied transparent Spinny artwork beside the sidebar heading, in
empty results and on a chosen meal card. Match poses to app states while keeping
the wheel and controls usable. Check desktop/mobile layout and reduced motion.
Siriphanaphon's mascot creation and implementation commits are listed in
EVIDENCE.md.

The teammate login merge then keeps accounts working alongside management,
totals, areas and Spinny. Install account and management schemas, support Italian
in imports/display, and check login and restore in isolated PostgreSQL. That
historical step was authorized for publication with the message `merge conflict`.

## 5. Settings and location controls — 2–3 December

| Change | Purpose and planned check |
|---|---|
| Settings dropdown | Put an accessible gear beside the account controls. Move 3D and Show labels into on/off switches. Keep guest Log in beside the gear and signed-in Logout last. Check keyboard focus, Escape, outside click and desktop/mobile views. |
| Smaller text | Reduce action labels from 14px to 13px, including Logout, while keeping touch targets. Check computed sizes and screen fit, then pytest. |
| Location retry | Add Use my location below the switches for guests and signed-in users. Reuse geolocation, close Settings and return focus to the gear. Explain blocked permissions. Check denial, retry, success, timeout, old replies and mobile layout. Sync main and apply the report schema after backup. |
| Spinny favicon | Reuse the existing transparent default PNG on the map, login and My reviews pages. Keep the header logo and original icons. Check URLs, dimensions and served bytes; do not create replacement artwork. |
| Management in Settings | Move the existing trigger below Use my location and keep its ID/dialog behaviour. Close Settings before the dialog opens; restore focus to the visible gear on close. Keep Logout last and check keyboard/mobile behaviour. |
| Remove Settings location | Later remove the requested location button and event handlers. Keep My location in the area dropdown and update messages to point there. Check remaining Settings actions, area navigation and pytest. |

Earlier publication instructions in these steps describe past work. They do
not authorize a new push during the present documentation edit.

## 6. Hosted database and deployment — 3 December

### Prepare the personal repository

The team used Krittithee's GitHub repository as the source. In the Vercel setup
available to us, we could not deploy directly from that repository, so the
deployment plan used a matching copy in Blimmy's GitHub repository. Keep the
project version in sync for release; supply deployment secrets separately.
The repository links and website addresses are recorded in EVIDENCE.md.

Add a Vercel HTTP entry point, direct PostgreSQL access through the approved
psycopg dependency, shared database sessions and login throttling. Keep the
Docker/local workflow and existing filter/pick rules. Provide repeatable
schema/seed setup and deployment instructions. Check a temporary PostgreSQL
database, existing tests and new cloud integration cases.

At this preparation stage, work was to be pushed only to
`blimmy/What-Should-We-Eat`; the user would deploy later. No hosting resources
were to be created during that step.

### Merge upstream picker and login work

Merge upstream through `d4bee1a`, keeping Vercel support, PostgreSQL sessions
and the hosted administrator checks used at that time. Resolve the HTTP
conflict by keeping local login requirements and hosted access checks. Match
the management button to the server's permission response so members are not
shown a cloud editor they cannot use. Check the full suite with a disposable
database, JavaScript syntax and account visibility; record the results before
the authorized push to Blimmy's repository.

### Configure Neon and Vercel

Use the requested Neon project and production branch. Keep the Python adapter,
psycopg and existing accounts/reviews. Use pooled `DATABASE_URL` for the app
and direct `DATABASE_URL_UNPOOLED` for setup. Add npm build/start/setup commands;
load local dotenv files without overriding platform settings or publishing
secrets in Git or browser files.

Check schema/seed setup on a temporary Neon branch before production. Run pytest
and HTTP checks for accounts, reviews and catalog data. Configure the existing
Vercel project, deploy as authorized at that stage and check public endpoints.

Deployment exposed query parameters added by Vercel rewrites. Use only the URL
path for POST dispatch and add tests for query-bearing map, auth and management
requests. Add the requested `blim.in.th` domain. The user's THNIC account must
use the exact Vercel nameservers before DNS/HTTPS verification can finish.

### Synchronize repositories and voting

Combine upstream login-only management/voting and location-button removal with
hosted PostgreSQL, shared sessions and the routing fix. Use the five-vote flow
for signed-in users in local and hosted modes. Include the voting schema in
cloud setup, test in an isolated database and preserve production records.
The planned release at this stage synchronized both main branches and
redeployed `blim.in.th`.

## 7. Maximum budget only — 3 December

Remove the minimum-budget field from the home page and outgoing requests.
Give Max budget the full width. Keep the maximum inclusive, allow a blank
budget, and update the user-facing explanation. Check filtering, spin, reset,
invalid input and desktop/mobile layout, then run pytest.

## 8. Documentation review and remaining work

This edit reorganizes only PLAN.md and EVIDENCE.md, explains past decisions in
simpler English, and adds Siriphanaphon's contribution using Git history.
Napat's existing text stays unchanged. Check it against the original file,
keep failed/incomplete results visible, verify commit references, and run the
repository's required tests. Leave the changes local for the user's review;
do not commit or push them.

A completed user walkthrough is not recorded in the current evidence. Record
a real user's task, feedback and any resulting change when it happens. Update
member entries with supported work before final submission. Showing the last
verification date of restaurant/menu data is a proposed next improvement.

## 9. Post-presentation changes and contributions — 7 December

The main idea is to change "Manage Restaurant" behaviors, so the experience seems more "fair" with customers' ability to
change the restaurant list by voting. I had an idea of making a detector that auto-discard ongoing votes if something has changed
and we had another idea of using an admin account for change approval instead, but those don't answer how customers could spam
and make the voting list messy or taking away customers' autonomy for managing the restaurant list. So I decided to hard limit the proposal feature to one per restaurant, to encourage customers to focus on the ongoing proposals than making a new one while still retaining the freedom to managing the list themselves.

One last idea is to limit each proposal to 7-day duration to pair with the idea above. So one proposal won't stay forever and block other people from requesting change. Any ongoing proposals made before this change will obtain the full 7-day duration as if they were made recently. When 7-day duration limit has been reached, `0 day left`, the proposal is discarded and shown to the result as "not used — 7-day duration limit reached". Since the "Manage Restaurant" feature relies on popular votes, this ensures that the less popular one won't block the ability to change the restaurant list when 5/5 votes have not been reached in a reasonable time.

The existing behavior where a change that can no longer be applied is reported as "not used — the restaurant had changed" is kept unchanged in case of any unexpected behavior.

## Security patches — 4 December

The owner requested patches for the security review. Restrict catalog proposals
and confirmations to explicitly approved account IDs, defaulting to no approved
voters. Keep ordinary signup, browsing and reviews available. Scope HTTP login
throttling to a validated request source plus username and bound password input.
Add frame-denial headers to Vercel and the Python server. Document deployment
configuration and existing-vote review. Add regression checks, run pytest and
build validation, and keep these changes local without deploying.

## Merge conflict resolution — 8 December 2026

Combine the restored local changes with the latest upstream work. Preserve
Napat's contribution notes, proposal limits, seven-day expiry and migration
behavior. Keep voter authorization before expiry processing, retain both
deployment settings, and run pytest and the build before committing and pushing.
