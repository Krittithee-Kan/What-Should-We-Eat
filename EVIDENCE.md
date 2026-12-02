# Development evidence

Updated: 2026-12-02. Current results only.

## Verification
- `.venv/bin/python -m pytest -q` — **251 passed**. Python compilation and
  syntax checks for map, management, login and account JavaScript passed.
- Isolated PostgreSQL/browser checks passed for search, add/edit/delete/restore,
  stable menu IDs, unknown prices, stale-edit rejection and map/totals refresh.
- Teammate login integration passed signup, wrong/correct password, logout and
  guest checks. The database application role can create/read accounts.
- Seven area destinations, Hide/Show labels and desktop/mobile layouts passed;
  account controls and management coexist at 320–1440 px without header overlap.
  No browser page errors. Spinny states and reduced motion were also checked.
- Published seed reproduced 470 restaurants / 2,097 branch menus in a temporary
  database; repeated imports preserved existing edits. Italian is supported in
  the database, imports and UI. Salaya One's five restaurants belong to Tang Sin.
- Live Manage search/Edit loaded real menus. Test writes used temporary databases;
  the live catalog remains 470 restaurants / 2,097 menu items. Backup taken before
  installing the merged management/account schemas.

## Limits
- Unknown prices remain null; brand menus stay separate from branch-picker data.
  Prices and business status are not verified current. External map tiles may fail.
- Restore data recovers restaurants deleted through the editor, with saved menus.
- Setup: `database/README.md`. Collection evidence:
  `../restaurant-dataset/next-release/collections/`.

## Team and AI use
- Member contributions: Krittithee Kanjanapinchote, Siriphanaphon Sirikun and
  Napat Oonsamatham — pending.
- Codex and GitHub Copilot assisted implementation, UI review and test work.
