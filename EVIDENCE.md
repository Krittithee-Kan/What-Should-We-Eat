# Development evidence

Updated: 2026-12-02. Keep only important results for the current version; omit
minor visual changes, repeated checks and superseded implementation history.

## Verification
- Published seed restored all 470 restaurants / 2,097 branch menus exactly in an
  isolated database; repeated imports preserved data and local edits. Salaya One's
  five restaurants moved to Tang Sin. Snapshot excludes credentials/account data.
- Current upstream suite: **219 passed** after adding its missing Italian display
  label (the upstream omission initially caused seven bootstrap failures).
- `.venv/bin/python -m pytest -q` — **177 passed**.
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
