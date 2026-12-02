# Development evidence

Updated: 2026-12-02. Keep only important results for the current version; omit
minor visual changes, repeated checks and superseded implementation history.

## Verification
- `.venv/bin/python -m pytest -q` — **205 passed**.
- Isolated PostgreSQL/browser checks passed for Manage search, add/edit/delete,
  stable menu IDs, unknown prices, stale-edit rejection and map/totals refresh.
  Live Manage search/Edit loaded real data; test writes stayed in a temporary database.
- Spinny states, seven area destinations and floating labels passed desktop/mobile
  browser checks, including reduced motion; no page errors.
- `node --check web/map.js` and `git diff --check` — passed.
- Recorded Chromium checks passed for budget/cuisine/dish/area filters,
  Spin, Surprise, reset, restaurant details and Google Maps links; no page errors.
- Desktop/mobile checks passed, including GPS denial and header totals at
  320–1440 px. Totals include unpriced branch menus and stay independent of filters.
- Database checks passed for constraints, source preservation, repeat imports,
  read-only access, persistence and backup restoration. All eight areas have data.

## Behaviour and limits
- Python owns filtering and selection. A dish must satisfy all selected filters;
  invalid price ranges block Spin, and no matches never relax the filters.
- The app reads PostgreSQL; database failure shows unavailable instead of demo data.
  Unknown prices stay null; brand menus remain separate from branch-picker data.
- Counts change as data is imported. Detailed collection evidence is in
  `../restaurant-dataset/next-release/collections/`; database setup is in
  `database/README.md`. Listed prices and business status may be outdated;
  some canteen prices are historical. Basemap availability depends on external tiles.

## Team and AI use
- Member contributions: Krittithee Kanjanapinchote, Siriphanaphon Sirikun and
  Napat Oonsamatham — pending.
- Codex and GitHub Copilot assisted implementation, UI review and test work.

### 2026-12-02 — Expansion 04
Expected expansion04 checks: additive distinct restaurant/menu coverage, unchanged original rows and ZIP evidence, source-backed coordinates within10km, no zero placeholders or duplicate imports, all8area filters and exact-price picker working live. Record actual test/import results and unresolved menu gaps.

Expansion 04 actual results: imported 15 restaurants and 95 branch variants across 22 restaurants after backup. Live totals: 470 mapped, 232 with any menus, 209 with exact branch prices, 1,748 branch variants, 125 separate brand rows. Integrity checks passed for preserved original rows/ZIP archive and statuses, IDs, foreign keys, Haversine radius, English display labels, null prices, provenance and the 330-baht Anya correction. Repeated manifest and area imports left all row/audit-run counts unchanged. All eight live area filters, unions, price/dish intersections and exact picker passed. Chromium reload saw 470 restaurants; budget/cuisine/dish/Tang Sin/canteen/market filters and picker passed without page errors. Pytest: 177 passed. Final backup archive listing checked; this is not a new restore test. MLC/SH additional stall-menu evidence remains unresolved; listed prices are not verified current. Detailed report and screenshots: next-release/collections/2026-12-02-expansion-04/.

### 2026-12-02 — Existing restaurant menu fill 05
Expected menu-fill-05 checks: unchanged restaurant count and original rows; new branch menus across distinct existing restaurants; preserved nulls, price qualifiers and source evidence; no duplicate import; live filters and exact picker plus pytest pass. Record actual counts and limitations.

## Restore Manage Restaurant: expected checks (2026-12-02)

Expected: the top Manage Restaurant button opens the original add/delete saved-list dialog; menu rows use Python-provided choices; invalid submissions display Python validation errors; adding and deleting persist through the existing API; closing restores access to the map. Desktop and mobile layouts should fit the viewport. Tests must not alter saved/restaurants.json or the imported database. Run the existing pytest suite and record actual results below.

### Actual Manage Restaurant verification (2026-12-02)

`node --check web/manage.js` passed. `.venv/bin/python -m pytest -q`: **177 passed in 0.12s**. Playwright with existing local Chromium passed live localhost:5173 dialog open/close and temporary-storage localhost:5174 checks: Python validation errors, adding a restaurant/menu, persistence after reload, two-click deletion, add/remove dish rows, and no page/dialog horizontal overflow at widths 1440, 820, 700, 390 and 320. Zero browser page errors were captured. Desktop and mobile screenshots were visually inspected. Mutation checks used a temporary empty JSON file; the live saved list was only read. No application rules, database data or database documentation were changed by this UI task. Original Git reference: d239e55 web/index.html and web/app.js.

Menu fill 05 actual: 74 branch observations imported into 19 existing empty restaurants after backup (57 exact listed prices, 17 null). Restaurants remain470; any-menu coverage251; usable-price restaurants224; active branch variants1822. All previous restaurant/menu/ZIP rows and archive hash preserved; one reviewed area reassignment only. IDs, foreign keys, distance, supported labels, nulls, provenance, Anya330 correction and repeated-import counts passed. Live API all8area filters/unions/intersections and exact picker passed. Chromium reload, price/cuisine/dish/TangSin/canteen/market filters and picker passed with no page errors after Manage restoration. Pytest177 passed in0.14s; manage.js syntax and git diff --check passed. Final backup archive listing checked. See menu-fill-05/report.json, browser-verification.json, idempotence.json and ui-verification/. Prices remain unverified-current;219mapped restaurants still need menus.

### Existing small-menu fill06
Expected fill06: no restaurant/area/original-row changes, source-backed menu additions across low-menu branches, no semantic duplicate items, null and price qualifiers preserved, repeat-import integrity and live app filtering/picking pass. Record actual results.

### Small-menu fill 06 actual results

Imported 275 menu observations into 59 existing low-menu branches: 263 exact source-listed amounts and 12 null prices. Mapped count remains 470; branch variants are 2,097; 251 restaurants have any menus and 225 have usable exact branch prices. All 29 integrity/API checks passed; every new menu appeared in the live detail API. Existing restaurant/menu/ZIP records, area assignments and raw restaurant evidence were preserved. Repeat import changed no counts. Live Chromium reload, filters and picking passed with no page errors; pytest: 177 passed in 0.14s. Pre-import and final backups created, final archive listing checked. Initial verification harness incorrectly expected menu_items in summary API results (KeyError); it was corrected to inspect restaurant-detail responses, then passed. No application bug or UI change was required. Artifacts: `/Users/blimmy/restaurant-dataset/next-release/collections/2026-12-02-menu-fill-06`.
