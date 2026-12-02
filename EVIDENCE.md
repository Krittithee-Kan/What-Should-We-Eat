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
- Published seed reproduced 470 restaurants / 2,188 branch menus in a temporary
  database; repeated imports preserved existing edits. Italian is supported in
  the database, imports and UI. Salaya One's five restaurants belong to Tang Sin.
- Live Manage search/Edit loaded real menus. Test writes used temporary databases;
  the live catalog remains 470 restaurants / 2,188 menu items. Backup taken before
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

### Italian menu fill 07 expected checks

Expect source-backed new Italian menu observations, no duplicate dishes or original restaurant/menu/area changes, preserved null prices and source qualifiers, stable IDs and foreign keys, unchanged radius, repeat-import idempotence and passing live western filters/picker plus pytest. Record observed results after import.

Additional expected checks: newly covered empty branches, live Italian filtering/picking, credential-free seed export, clean temporary database import matching the live catalog, repeat import preserving edits, and verified remote commit after push.

Settings expected: guest Log in remains beside the gear; authenticated Logout is last. Both switches mirror real map state, labels and 3D behave as before, keyboard/outside dismissal work, no overflow at mobile widths, logout uses existing endpoint, and all tests pass.

### Italian collection and Settings actual results

- Imported 91 menus across 18 existing branches: 66 Italian, 81 exact source-listed amounts, ten null prices, and eight previously empty branches covered. Live totals: 470 mapped restaurants, 2,188 branch menus, 259 restaurants with any menus and 233 with usable exact branch prices. No original rows or areas changed.
- All 29 integrity/API checks passed; all new menus visible. Independent review caught one next-dish price association before import; that price was cleared. Repeat imports changed no counts. Pre-import and final backups created.
- Live Chromium reload, Italian noodle/budget filtering and picking passed; a newly imported Pizza Company Boonthavorn dish was selected. All eight area API filters passed. The initial copied browser harness accidentally used a 50-baht maximum while expecting 100 for Tang Sin; its input was corrected and the full run passed. No application defect caused that timeout.
- Shared seed clean restore exactly matched the live catalog, with 470 restaurants, 2,188 branch menus and 111 displayed brand rows. Repeated seed imports preserved data and an intentional temporary edit. Temporary database removed. Export excludes credentials, accounts, local paths, raw pages/images and private histories, retaining compact public price/source metadata and historical dates.
- Settings gear preserves guest Log in beside it and puts authenticated Logout last. Real 3D pitch/building visibility and area labels, keyboard/Tab/outside dismissal, Escape preserving selected restaurant, switches before map initialization, reduced motion and 320/390/820/1440 layouts passed. Authentication/logout endpoints were mocked for those browser checks; no live account was modified. No page errors.
- Final `.venv/bin/python -m pytest -q`: 251 passed in 0.83s. JavaScript syntax and git whitespace checks passed.
- Detailed artifacts: `../restaurant-dataset/next-release/collections/2026-12-02-italian-menu-fill-07/`.

Smaller Settings expected: both switch labels and Logout render at 13px; 44px minimum touch targets and dropdown fit remain intact; existing tests pass.

Smaller Settings actual: pytest passed (251 tests). Browser checks at 390px and 1440px confirmed 13px labels and Logout, 48px switch targets, a 44px Logout target, and a dropdown inside the viewport with no JavaScript errors. An initial bounds assertion ran during layout motion and failed; the repeat waited for fonts and settled layout and passed at both widths. `git diff --check` passed.
