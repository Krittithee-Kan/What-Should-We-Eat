# Development evidence

### Maximum budget only — expected

The user requests only Max budget: no minimum field or min_price in browser
requests. Max 60 includes dishes at 60 and below; blank/reset removes the budget
limit. Negative input still reports an error. Check desktop/mobile filtering and
spin without JavaScript errors and run the existing price-boundary tests and
full pytest suite.

### Maximum budget only — actual

- Chromium at 1440px and 390px passed: one full-width Max budget field, no
  minimum field/payload, successful filtering and spin with max 60, rejection
  of negative input, and reset restoring the original dish count. No page errors.
- Existing inclusive-price tests cover max 60 with both a 50-baht and a
  60-baht dish eligible. Full pytest: 339 passed, 4 skipped in 5.20s.
- Initial test collection needed the psycopg dependency from the newly synced
  requirements.txt; installing the existing requirements resolved it. The first
  browser harness read `price` instead of the API's `price_thb`; correcting the
  harness passed at both widths.
- `npm run build` and `git diff --check` passed. Browser harness/screenshots:
  `/tmp/wswe-max-budget-check.cjs`, `/tmp/wswe-max-budget-{1440,390}.png`.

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
   — pending.

### Napat Oonsamatham
- My technical contribution: I tested filter, pick, validate, and storage features. I implemented and tested 6 more verifiable restaurants with a new "Italian" cuisine, making sure that the addition does not interfere the previous tests. And debugged the filter hover highlight and UI cluster issue on mobile.
- References: `tests/``test_filter.py`,`test_pick.py`,`test_validate.py`,`test_storage.py`,`test_sample_restaurants.py` (only on dataset check). `7d0144b` and `8783ec0` for UI debugs.
- What I inspected: I reviewed part of my tests and AI suggested tests to observe if there were differences to what I expected before testing and checked if the tests cover enough cases. I tested UI on mobile manually and found 2 minor issues.
- My decision and reason: I accepted the tests because I manually checked them to see if the tests made sense and answered the cases. Some were different than what I thought of, but ultimately the same tests I've had/expected. I accepted the UI debugs because I tested them with bundled demo catalog locally and it seemed fixed.
- Supporting evidence: `uv run --with pytest pytest -q` passed and I checked that the tests covered enough important cases. UI debugs were tested using local bundled demo catalog.

## AI use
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

### Settings location retry — expected

Settings exposes Use my location for guests and signed-in users. The action calls the existing geolocation flow, reflects pending state, updates the location on success and gives actionable denied/unavailable feedback. Selecting an area cancels stale location results. Existing switches, account links, layout and pytest remain functional. No real user location or account mutations are needed for browser checks.

Spinny favicon expected: all three pages declare the existing 128px transparent Spinny PNG and serve it successfully; location flow and existing controls still pass browser checks.

### Settings location retry and Spinny favicon — actual

- Chromium checks passed at 1440px (guest) and 390px (mock signed-in user), using simulated geolocation: denial, retry, pending/disabled feedback, success marker, timeout recovery, keyboard activation and focus return, and ignoring a stale GPS result after area navigation. Both existing switches and authenticated-only Logout remain functional; no panel overflow or JavaScript errors. Button target is at least 44px. Screenshots and harness are in `/tmp/wswe-settings-location-*`.
- All three HTML pages reference the existing transparent 128×128 Spinny PNG. Served icon bytes match the source asset. Original icon files and header logo remain unchanged.
- `.venv/bin/python -m pytest -q`: 314 passed in 0.95s. JavaScript syntax and `git diff --check` passed.
- Synced main through 31cfc29. Backed up the database, applied its existing report_schema.sql and restarted the current Python app. The reviews endpoint returns HTTP 200; the reports endpoint correctly returns HTTP 401 for the unauthenticated check (reports require login). Catalog remains 470 restaurants and 2,188 branch menus. No account/review/report content was created by these checks.

### Manage Restaurant in Settings — expected

Only one management trigger exists, inside Settings. It opens the existing database management dialog; closing by button or Escape returns focus to the visible gear. The dropdown fits mobile and desktop, guests retain access, signed-in Logout remains last, existing location/switch actions work, and pytest passes. Browser checks only read restaurant data.

### Manage Restaurant in Settings — actual

- Moved the existing trigger into Settings after Use my location. It retains the original dialog and database logic; Logout remains last for signed-in users.
- Browser checks passed at 1440px (guest) and 390px (mock signed-in user): one trigger, dialog loads real restaurant rows, keyboard activation, close-button/Escape dismissal after loading, focus restored to the gear, 44px minimum target and no dropdown overflow or page errors. No restaurant data was changed.
- Initial browser check found focus left the modal when loading disabled its controls. Explicitly focusing the dialog after disabling controls fixed it. A subsequent test pressed Escape during loading; the existing busy guard correctly prevented closing. The test was corrected to wait for loading, then passed.
- Existing location denial/retry/success/timeout/stale-result checks, switches and favicon checks also passed. Screenshots and harness: `/tmp/wswe-manage-settings-*`.
- Final pytest: 314 passed in 0.86s. JavaScript syntax and git whitespace checks passed.

### 2026-12-03 — Vercel and hosted PostgreSQL preparation — actual

- Existing suite passed: 314 tests. After adding cloud tests, the complete run with `WSWE_TEST_DATABASE_URL` passed: **326 tests**. Integration used a disposable PostgreSQL 16 container and a database-owner role without superuser privileges; the existing local application database was not changed.
- Fresh cloud schema/seed loaded 470 restaurants and 2,188 branch menus. Repeated setup preserved a deliberate edit. Two independent HTTP processes shared accounts/sessions and reviews. Session expiry/logout, shared login throttling, menu report writes/reads, administrator edits, stale-revision rejection, guest denial (including a spoofed localhost header), cross-origin refusal, Secure cookies and blocked legacy filesystem writes passed.
- `@vercel/python` 35.0.1 built the Python 3.12 function with app code, web assets, psycopg and its binary dependency; database setup/seed and tests were excluded from the function bundle. Initial local builder harness reused its input directory as output and truncated temporary copies; corrected the harness to use separate input/work directories and rebuilt successfully. Repository source files were unaffected.
- Invoked the generated Vercel runtime locally against the disposable database: `/api/map/bootstrap` and `/api/auth/me` returned HTTP 200, with catalog count 470. Used the local native psycopg installation for this macOS runtime check; the generated deployment bundle contains Linux binaries.
- `node --check web/account.js` and `git diff --check` passed.
- No Neon database or Vercel project was provisioned and no deployment was initiated. A live provider deployment still requires the user to initialize their online database, set `DATABASE_URL` and deploy. `docs/VERCEL.md` gives those steps.

### 2026-12-03 — Upstream sync into blimmy/main — actual

- Merged upstream commits 8fbb862, 1d56143 and d4bee1a: nearest-branch
  selection, unique restaurant/dish totals, unpriced dishes without a budget,
  and authenticated restaurant management.
- Resolved app/web.py conflict by retaining hosted administrator/origin checks
  alongside upstream login enforcement. Reconciled account.js so signed-in
  non-admin users cannot see the hosted editor; local guests have no management
  capability. Session-store failures return HTTP 503.
- Full pytest with WSWE_TEST_DATABASE_URL: **339 passed in 4.41s**. Used a new
  disposable PostgreSQL 16 container and a non-superuser database-owner role.
  Tests include cross-process cloud sessions, accounts, reviews, reports, admin
  writes, non-admin refusal, seed replay and the upstream picker changes.
- Node syntax checks passed for account.js and map.js; git diff --check passed.
  A Node VM account-rendering harness passed guest, hosted member, admin, local
  member and failed-fetch management visibility checks. No browser visual check
  was performed for this merge.
- Read-only requests to the existing Vercel site's map/bootstrap and auth/me
  both returned HTTP 503 before this update was pushed. Online database
  configuration remains a separate setup step; no production data was changed.

### 2026-12-03 — Neon production and Vercel deployment — actual

- Installed Neon CLI 9.12.4, completed browser authentication, linked the
  requested project young-pine-69468084 / production, and ran `neon deploy`.
  Output: `No changes — branch production already matches the policy`; Postgres
  variables were pulled into ignored .env.local. Used the installed neon and
  neon-postgres skills; retained psycopg and the existing account implementation.
- Validated schema/seed on a disposable Neon branch first. Production was empty
  before setup. `npm run db:setup` reported `Ready: 470 restaurants, 2188 branch
  menus; database size 12 MB.` Setup prefers the direct URL; app uses pooling.
- `npm run build` passed: Python function/application compilation, syntax of
  nine browser JavaScript files, database schema construction and seed checksum.
- Full pytest against disposable PostgreSQL 16 with a non-superuser database
  owner: **342 passed in 5.18s**. Includes query-bearing Vercel routes, direct
  setup URL selection and all cloud integration tests.
- Three Neon integration cases passed (seed replay, shared session persistence,
  login throttling). The longer two-process HTTP test hit intermittent HTTP 503
  and a 30-second timeout over the local-to-Neon connection. It passed on the
  disposable local database; do not represent the full Neon pytest run as passed.
- Both local npm start with Neon and the deployed production site passed the
  full catalog/budget/spin/signup/session/review/logout/login verification.
  `npm run check:cloud -- https://what-should-we-eat-two.vercel.app` passed every
  check, including a direct database read of the password hash and review.
  Each temporary verification account, session and review was removed.
- Vercel project what-should-we-eat received pooled DATABASE_URL as a Production
  Secret. Deployment 72yoh8QvZy2JWXpvANXuPhaHj7C1 reached READY and was aliased
  to https://what-should-we-eat-two.vercel.app. Vercel built Python 3.12.
- First live deployment exposed a real routing bug: Vercel appends ?path=... to
  rewritten requests, so exact POST-route comparisons returned 404. Normalizing
  POST paths and adding regression coverage fixed map/auth/manage/report routes.
- Initial test harness incorrectly exported cloud variables into unit tests
  and used libpq connection syntax where the test guard required a URL. Fixed
  the harness. Its failure diagnostics exposed a database credential; rotated
  the production role password, refreshed local env and only then configured
  Vercel. The temporary Neon branch and its credentials were removed afterwards.
- A rerun after an interrupted admin test initially made a no-op name edit;
  changed the fixture to a unique name per run so stale-write rejection remains
  meaningful without weakening the assertion. Initial local port 5174 was busy;
  used 52731. No other running application was stopped.
- Deployment dry run inspected 155 source files and excluded dotenv files.
  Environment precedence and pooled/direct URL selection checks passed.
- Added blim.in.th to the existing Vercel project. THNIC WHOIS reports ACTIVE,
  expiry 13 May 2027. Vercel requires ns1.vercel-dns.com and ns2.vercel-dns.com.
  User reported saving the change in THNIC; DNS delegation/HTTPS were still
  pending at the last check. The vercel.app URL works while propagation completes.

Remove Settings location expected: no location action inside Settings; remaining controls and My location in the area dropdown work without JavaScript errors; pytest passes.

Remove Settings location actual: browser checks passed at 390px and 1440px for removal, switches, Escape, dropdown GPS retry and area navigation; no page errors. JavaScript syntax and whitespace checks passed. Pytest: 320 passed, 1 failed (`test_logged_in_users_can_use_manage_restaurant`, POST returned 400). The same failure reproduces on unmodified HEAD in a temporary checkout; unrelated to this UI removal.

Sync/deploy expected: both repositories have identical commits; guest management is refused; signed-in members can propose/vote but one user cannot apply changes; five distinct votes apply once; hosted sessions/query routing, map, reviews and settings still work. Validate additive schema before production migration.

Sync/deploy actual (2026-12-03): full suite **343 passed**, including all four hosted integration cases against disposable PostgreSQL. Build and whitespace checks passed. Neon checks covered persistent sessions, throttling, reviews/reports, five distinct votes, duplicate votes and withdrawal. They exposed stale no-op proposals returning 400 instead of 409; the revision check was fixed and retested on Neon and in the full suite. Desktop/mobile browser checks passed for signed-in management, pending proposals, withdrawal and Settings removal. The initial browser harness missed the collapsed coordinate fields; opening them resolved the test timeout. Voting-schema migration passed on a Neon branch and production: all 22 existing tables unchanged, 470 restaurants / 2,188 menus retained. No production restaurant edits were used for verification.
