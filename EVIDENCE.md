# Development evidence

This file explains who contributed, what we checked, what happened, and what
we still do not know. [PLAN.md](PLAN.md) explains how the plan changed.

The records below describe different stages of development. Test totals belong
to the stated run and environment; they are not one current total. An earlier
failed check stays in the record even when a later change fixes the problem.

## Member contributions

### Siriphanaphon Sirikun — 6680085 — GitHub: Blimmy

I worked on restaurant data, the desktop-to-web transition, the map and meal
wheel, PostgreSQL, restaurant management, Spinny, Settings, deployment and
security. AI assisted implementation, debugging and checks. Earlier designs
that were later replaced are identified below.

#### Early data, interface and budget controls

I added 19 restaurants and 266 source-listed menu entries, English names,
cuisine/category choices and sample/presentation tests. I built the first
`tkinter` interface with price and food filters, matching restaurants and a
random choice, separating controls, labels and theme code under `app/ui/`.
[336c90a], [e228a09]

I expanded and revised the demo dataset to 200 restaurants and 1,784 menus.
Its comments identify 266 listed prices, 614 estimated prices and 904 added
placeholder menus; this was not a verified current catalog. The later
PostgreSQL dataset has separate source evidence. [09d10a3], [9552ca9]

I added the Python-backed browser UI in `web/index.html`, `web/app.js` and
`web/styles.css`, with filtering, matching dishes and animated filtered/surprise
choices returned by Python. I also revised the desktop controls and both
interfaces' button colors. [95afa8f], [7edbda5], [16efec7]

For the web-only version, I removed the desktop UI, moved use cases and response
construction into `app/logic/web.py`, kept display helpers in
`app/presentation.py`, and made `app/web.py` the HTTP adapter. Web-logic and
presentation tests check these rules without a browser. [3731bdf]

I replaced the price slider with validated minimum/maximum inputs, then
simplified the map to maximum only. Blank means no budget limit, negative
values are rejected, and a maximum of 60 includes a 60-baht dish. Tests and
recorded desktop/mobile checks covered validation, filtering, spinning and
reset. [d239e55], [809d0e7]

#### PostgreSQL, imports and shared catalog

I added Docker Compose and PostgreSQL tables for parent locations, restaurants,
menus, cuisines and dish types, with separate source/evidence records and
catalog views including distance from Mahidol Salaya. `database/manage.py`
and `database/verify.py` support setup, maintenance and verification; import
scripts handle ZIP data, bulk data, areas and reviewed collections. [8c72e35]

Imports validate IDs, classifications, coordinates within the 10 km boundary,
source URLs, dates and price metadata. Unknown prices stay null, withdrawals
and identity mappings retain their evidence, and malformed records are tested.
Imports preserve existing IDs and edits, so changed source prices require an
explicit update. [8c72e35]

I published a SQL seed and checksum manifest containing 470 restaurants,
2,097 branch menus and 692 unknown prices, with brand menus stored separately.
[2d1efbe]

The Italian-menu update added 91 menus across 18 branches: 66 Italian dishes,
81 exact source-listed prices and ten null prices. Eight empty branches gained
menus, bringing the snapshot to 470 restaurants, 2,188 branch menus and 702
unknown prices. These are historical counts. [2cdb163]

I added `database/export_seed.py` to export public catalog/source metadata
without accounts, credentials, private histories, raw pages or local paths.
Seed replay inserts missing IDs and preserves edits; recorded clean-import and
replay checks verified the catalog and a deliberate temporary edit. [2cdb163]

#### Map, meal wheel and restaurant management

I connected PostgreSQL through `app/data/postgres_catalog.py` and added catalog,
geographic and area helpers under `app/map/`. `app/map/service.py` returns one
filtered result for both the restaurant list and map pins, plus details, meal
choices, distances and Google Maps links. Explicit file/demo catalogs remain
available; tests cover filters, coordinates, loading and the database adapter.
Earlier road-data preparation, routing helpers and licensing notes remain in
the repository, but the in-app route-preview flow was removed. [01303ff]

I built the MapLibre interface and dish wheel with pins, clusters, restaurant
and menu details, filters, filtered/surprise spins, location handling, reset,
icons and responsive layouts. Selection highlights a restaurant and moves the
map to it. Cancellation/version checks reject stale responses and spin results;
animations respect reduced motion. [8ce7fbb]

I added tested navigation bounds and labels for seven areas: campus, canteens,
university entrances, Tang Sin/Salaya One, market/station, The Fourth and
Central Salaya. [4b25164]

I added database-backed search, add/edit/delete/restore and a management dialog.
`app/logic/manage.py` validates restaurant fields, coordinates, menu IDs and
prices. Deletion uses `active=false`; revision checks reject stale edits,
audit records retain changes, stable menu IDs are preserved where appropriate,
and successful edits refresh the catalog. Restore excludes source withdrawals.
Tests cover forms, search, revisions and restoration. This direct editor later
became a proposal/voting workflow through teammates' work and my integration.
[b0f76a4]

#### Spinny, Settings and review layout

I created eight Spinny poses in 128px and 256px sizes: default, searching,
hungry, happy, celebrate, dizzy, no-results and thinking-full. The UI changes
poses with searching, spinning and results, alongside text messages. I later
used its transparent 128px image as the map, login and My reviews favicon,
retaining the original icons/header logo and checking the served image bytes.
[4958ec7], [6279555]

I moved 3D, Show labels and signed-in Logout into Settings, kept guest login,
and added keyboard opening, Escape/outside-click dismissal, focus handling and
switch states. I reduced text to 13px while retaining touch targets.
[2cdb163], [8693f20]

I added location retry with pending, denial, timeout and success feedback,
ignoring stale location callbacks after navigation. I later removed its
Settings button while retaining My location in the area dropdown. I also moved
Manage Restaurant into Settings, closing the menu on opening its dialog and
returning focus on closing. [6279555], [11bffca], [6960cf1]

I moved Krittithee's existing review list above the rating/comment form and
Update/Delete controls, keeping the heading and summary above it and adding
spacing before the form/login prompt. [008548a]

#### Hosted database and deployment

I added Vercel's Python entry point, runtime/configuration and deployment
exclusions. `app/data/cloud_postgres.py` uses psycopg with encrypted remote
connections, parameter binding, query timeouts and generic client errors.
I adapted the user, review, report, catalog and management repositories to it.
[d4ccc9f]

I extended Krittithee's login implementation with PostgreSQL session and
login-attempt stores. Sessions store token hashes and support expiry/logout
across processes. Hosted access checks, cross-origin checks, Secure cookies
and refusal of old file-write endpoints were covered by cloud unit/integration
tests; management permissions evolved with voting and the later security patch.
[d4ccc9f]

I added cloud database setup, `neon.ts`, deployment instructions and npm
commands. `scripts/python.mjs` supplies environment settings; the build checks
Python, JavaScript, schema construction and catalog checksums; the cloud-check
script verifies deployment and cleans up temporary test data. [d4ccc9f],
[d3461a8]

The deployment record covers a temporary Neon test branch, loading 470
restaurants/2,188 menus, Vercel database configuration and Python 3.12 deployment.
I connected `blim.in.th`, although its DNS/HTTPS was still pending at that check.
These records do not establish current site availability. [d3461a8]

I fixed Vercel's `?path=...` rewrites causing routing 404s by dispatching on the
URL path. Regression tests cover query-bearing map, authentication and
management requests. I also corrected setup-connection/test configuration;
a credential exposed by a failed test script was rotated and deployment
settings refreshed. A two-process Neon test timed out despite passing on
local disposable PostgreSQL; that limitation remains recorded. [d3461a8]

#### Integration and conflict resolution

- [e1dee05]: Combined map, management and Spinny with catalog/account work;
  retained management/auth routes, added Italian-import support and a regression
  test, and adjusted header/map sizing.
- [71c8717]: Integrated Krittithee's nearest-branch picker, unique totals,
  unpriced-dish behavior and login requirements while retaining hosted sessions,
  matching management-button visibility to server permissions and adding checks.
- [e18d4b7]: Integrated voting with cloud setup and deployment. Checks cover five
  distinct votes, duplicates, withdrawal and applying once. I fixed stale
  revisions to return a conflict before the no-change comparison.
- [008548a]: Resolved restored-local-work conflicts while retaining Napat's notes,
  proposal limits, seven-day expiry and migration behavior. I combined approval
  checks with expiry, retained `CRON_SECRET` and `TRUSTED_VOTER_IDS`, and approved
  the expiry test's account without changing its assertions. This is a normal
  commit containing conflict resolutions; the preceding three are merge commits.

#### Security patches

I added `app/auth/voters.py` to restrict restaurant proposals/votes and
menu-report submissions/confirmations to existing IDs in `TRUSTED_VOTER_IDS`.
An empty list denies access; signup, a claimed username or forged JSON user IDs
cannot grant it. Approved users retain the five-vote workflow, while browsing
and reviews keep their existing rules. [008548a]

I scoped HTTP login throttling by source IP and username, using hashed keys in
the shared store. `app/auth/request_source.py` uses the socket peer outside
Vercel and validates Vercel's forwarding header when hosted. Spoofed forwarding
headers outside Vercel cannot change the bucket, and one source's failures do
not consume another source's allowance.

I capped passwords at 128 characters before hashing/verification and hosted
authentication bodies at 4 KiB. Python and Vercel responses add
`Content-Security-Policy: frame-ancestors 'none'`, `X-Frame-Options: DENY` and
`X-Content-Type-Options: nosniff`. The CSP limits framing to reduce clickjacking
risk without restricting map scripts, images or requests.

`tests/test_security.py` covers approval/default denial, forged identities,
source-specific throttling, forwarding headers, input limits and response
headers. Existing report, management and cloud fixtures use approved accounts;
authorization also precedes pending-list queries and expiry. [008548a]

Deployment needs actual approved IDs and review of historical votes: stored
votes are not removed automatically. A shared IP/username still shares a
throttle bucket, and this patch does not stop distributed guessing. Setup
requirements are documented in `docs/VERCEL.md`.

#### Documentation, checks and remaining work

I documented setup, backup/restore, provenance, seed replay, map behavior and
deployment in the project README/plan/evidence, database/source/seed guides,
`docs/MAP_DATA.md` and `docs/VERCEL.md`. I reorganized the history while preserving
Napat's text and corrected the unauthenticated reports check from 200 to its
actual 401 response. [1893710], [deee687], [278148a]

Recorded checks include Python tests, disposable PostgreSQL, seed replay,
desktop/mobile interaction, keyboard/focus, reduced motion, JavaScript and
deployment. Some browser checks used mocked accounts or simulated location.


### Krittithee Kanjanapinchote

I created the repository and worked on the filter and pick logic, accounts,
reviews, menu reports and voting, with AI assistance for implementation and
checks.

- Filter and pick: A restaurant matches only if one dish passes every chosen
  filter, so price, cuisine and dish type belong to each dish, not the
  restaurant. `pick_restaurant` turns a random number into a position in the
  matches, so tests can use fixed numbers. Files: `app/logic/filter.py`,
  `app/logic/pick.py`. Commits:
  [cde7346](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/cde7346),
  [e25b7da](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/e25b7da),
  [7c19885](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/7c19885).
- Accounts and reviews: Added a login page with guest mode, hashed passwords
  and a limit on wrong login tries. Logged-in users can give 1 to 5 stars and a
  comment, then see and edit them on My reviews. Commits:
  [1b3ef59](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/1b3ef59),
  [cb5e042](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/cb5e042),
  [91967dd](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/91967dd).
- Menu reports and voting: Logged-in users can report a new dish, a changed
  price or a missing price. Nothing changes until 5 different users confirm.
  Each user has one vote, and removing a vote removes only that user's vote.
  The same rule now applies to every Manage Restaurant change. Commits:
  [31cfc29](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/31cfc29),
  [4161f45](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/4161f45).
- Fair picking: The wheel uses only the nearest branch of a chain, so a chain
  with many branches does not get more chances. Dishes without a price join
  the wheel only when no budget is set. The header counts each restaurant and
  dish once. Commits:
  [8fbb862](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/8fbb862),
  [1d56143](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/1d56143),
  [d4bee1a](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/d4bee1a).
- Location pin: Replaced the latitude and longitude boxes in Manage Restaurant
  with a map where you drop a pin. Commit:
  [fbe87d8](https://github.com/Krittithee-Kan/What-Should-We-Eat/commit/fbe87d8).

One correction was the price limit. The first rule treated a maximum of 60 as
strictly less than 60, so a 60-baht dish was hidden. I changed it to "60 or
less", because a student with 60 baht can afford that dish.
`test_filter_by_max_price_includes_the_limit` in `tests/test_filter.py` checks
it. I also changed how dishes without a price are handled: the first version
left all of them out, but with no budget there is nothing to check, so they now
join the wheel and show "Price not listed".

Siriphanaphon connected my filter and pick logic to the map and database and
moved login sessions to PostgreSQL for the deployed site. Napat tested filter,
pick, validate and storage and describes his own work below. Tests for the
report and vote rules are in `tests/test_reports.py`.

These checks confirm the rules on tested inputs, not whether prices are current
or whether 5 votes is the right number for real users. The vote rule has not
been tried with real users yet, so a user walkthrough is still needed. My
proposed next improvement is one page that lists every report waiting for
votes, so reports reach 5 confirmations faster.

### Napat Oonsamatham
- My technical contribution: I tested filter, pick, validate, and storage features. I
  implemented and tested 6 more verifiable restaurants with a new "Italian"
  cuisine, making sure that the addition does not interfere with the previous
  tests. I also debugged the filter hover highlight and UI cluster issue on
  mobile. For the restaurant proposal limit, I implemented pending-proposal
  blocking in the database and management list, added the button explanation,
  then added seven-day expiry, migration grace for existing proposals,
  request-time and scheduled expiry checks, the expired-history message, and
  the pending countdown UI. And I added focused and opt-in integration tests.
  
- References: Existing tests: `tests/test_filter.py`, `tests/test_pick.py`,
  `tests/test_validate.py`, `tests/test_storage.py`, and
  `tests/test_sample_restaurants.py` (only on dataset check). UI debugging:
  `7d0144b` and `8783ec0`. 
  
  Proposal-limit files:
  `database/change_schema.sql`/`f8c8fa6`,
  `app/data/restaurant_admin.py`/`6ebb350`, `web/manage.js`/`c81ccba`,
  `web/manage.css`/`30f5cef`, `tests/test_cloud.py`/`7701004`,
  `tests/test_cloud_integration.py`/`e1189f4`, and
  `tests/test_restaurant_admin.py`/`e54cbde`.

  Seven-day expiry files: `database/change_schema.sql`/`3042fc0`,
  `app/web.py`/`ab897a2`, `vercel.json`/`25e7771`,
  `docs/VERCEL.md`/`6aab9fe`, `app/data/restaurant_admin.py`/`971f3c1`,
  `app/data/restaurant_changes.py`/`c950c3b`,
  `app/logic/restaurant_changes.py`/`5829390`,
  `web/manage-votes.js`/`3fa636c`, `web/manage-votes.css`/`bffc3bb`,
  `web/manage.js`/`42d25d2`, and `web/index.html`/`275670c`.
  Expiry tests: `tests/test_cloud.py`/`33c7791`,
  `tests/test_cloud_integration.py`/`1d99d5d`,
  `tests/test_manage_login.py`/`51dfade`,
  `tests/test_restaurant_admin.py`/`3f14b55`, and
  `tests/test_restaurant_changes.py`/`51f6185`.

- What I inspected: I reviewed part of my tests and AI suggested tests to
  observe if there were differences to what I expected before testing and
  checked if the tests cover enough cases. I tested UI on mobile manually and
  found 2 minor issues. For the proposal limit, I wrote the post-presentation
  plan and an expected test result, then reviewed AI decision confirmations with the plan.
  I extended the post-presentation plan and wrote an expected outcome for expiry behavior. 
  I skimmed through the test cases, the expected expiry behavior, and tested using Docker for localhost server.
  
- My decision and reason: I accepted the tests because I manually checked them
  to see if the tests made sense and answered the cases. Some were different
  than what I thought of, but ultimately the same tests I've had/expected. I
  accepted the UI debugs because I tested them with bundled demo catalog locally
  and it seemed fixed. For the proposal limit, I tested using the local Database-backed app and Docker
  and found that the actions are blocked only while any
  proposal is pending, existing competing proposals and their outdated
  outcome are preserved (block feature also retroactively made the existing proposals pending, blocking new actions, so
  this is ideal for the next update implementation), and other users' lists are updated on refresh/reopen rather than
  live-polling.
  For the 7-day limit, I chose a seven-day limit so a proposal cannot block
  restaurant actions indefinitely, while pending proposals present during
  migration receive a full seven days. Expiry takes priority at the deadline;
  the existing outdated-proposal behavior remains unchanged. The expiry result
  uses the em dash wording in `PLAN.md`. The results and unverified database cases are recorded in evidence 12. 
  I also tested the updated UI in the Docker workflow; Ctrl+F5 made the countdown visible.

- Supporting evidence: `uv run --with pytest pytest -q` passed and I checked
  that the tests covered enough important cases. UI debugs were tested using
  local bundled demo catalog. For the proposal limit, the focused pytest run
  returned **50 passed, 1 deselected**. Targeted
  `git diff --check` on the changed task files passed.
  For the 7-day limit, the focused proposal-management run returned
  **55 passed, 8 skipped, 1 deselected**. The full suite returned
  **344 passed, 8 skipped, 2 failed**; the failures and skipped PostgreSQL
  integration cases are detailed in evidence 12. The Docker browser showed the
  updated countdown after Ctrl+F5; only an actual expiry/unblocking outcome 
  were not reported as manually verified.

## AI use

- Codex, claude, and GitHub Copilot assisted implementation, UI review and test work.

## Repository used for deployment

The team's source repository is
[Krittithee-Kan/What-Should-We-Eat](https://github.com/Krittithee-Kan/What-Should-We-Eat).
In our Vercel setup, we could not deploy directly from that repository under
the teammate's account. We copied the project to
[blimmy/What-Should-We-Eat](https://github.com/blimmy/What-Should-We-Eat)
and used that repository for deployment.

For the synchronized release, both repositories had the same project code and
commit history. We did not rewrite the application for Blimmy's repository.
The deployment used the matching project version; database credentials and
other deployment settings were supplied separately through Vercel. The
sync/deploy record below documents the shared release. This describes our
setup at that time, not a rule that Vercel can never deploy another person's
repository. Later commits can make the two repositories differ again.

Website links from the existing project records:

- Main domain: [blim.in.th](https://blim.in.th).
- Vercel address: [what-should-we-eat-two.vercel.app](https://what-should-we-eat-two.vercel.app).

These links were not checked live during this documentation edit. The dated
deployment records below show what was verified at each stage.

## Checks and results

### 1. Restaurant data and Italian menu collection — 2 December

Expected: add dishes supported by saved sources, preserve existing IDs and
area assignments, and keep unknown prices and source qualifications. Repeated
imports should not add duplicates or overwrite edits. Check the database,
filters, picker and a clean import of the shared seed file. The seed is the SQL
file used to load the shared catalog into an empty database.

Results:

- Added 91 menus across 18 existing branches: 66 Italian dishes, 81 exact
  source-listed prices and ten null prices. Eight previously empty branches
  gained menus. No original rows or area assignments changed.
- The resulting catalog had 470 mapped restaurants and 2,188 branch menus.
  Of those restaurants, 259 had menus and 233 had usable exact branch prices.
  Salaya One's five restaurants belonged to Tang Sin. Italian was supported
  by the database, imports and interface.
- All 29 integrity/API checks passed and all new menus were visible. A second
  review found a price attached to the next dish before import; that price
  was cleared. Repeated imports did not change counts. Backups were taken
  before import and after completion.
- Live Chromium checks passed for reload, Italian noodle/budget filters and
  picking. A newly imported Pizza Company Boonthavorn dish was selected.
  All eight area API filters passed. One copied test script used a 50-baht
  maximum while expecting 100 for Tang Sin. Correcting that input fixed the
  check; the timeout was not an application defect.
- A clean seed import matched the live catalog: 470 restaurants, 2,188 branch
  menus and 111 displayed brand rows. Replaying the seed preserved the data
  and a deliberate temporary edit. The temporary database was removed.
- The exported seed excludes credentials, accounts, local paths, raw pages,
  images and private histories. It retains compact public price/source
  information and historical dates.
- The recorded pytest run passed **251 tests in 0.83s**. JavaScript syntax
  and Git whitespace checks passed.

Detailed artifacts:
`../restaurant-dataset/next-release/collections/2026-12-02-italian-menu-fill-07/`.

The earlier shared verification summary also records successful isolated
PostgreSQL/browser checks for search, add/edit/delete/restore, stable menu IDs,
unknown prices, stale-edit rejection and map/totals refresh. Login integration
covered signup, wrong and correct passwords, logout and guest access. The
application database role could create and read accounts. Live management
search/edit loaded real menus; test writes used temporary databases. A backup
was taken before installing the combined account and management schemas.

### 2. Settings and layout — 2 December

Expected: put the existing 3D and Show labels switches in Settings. Keep guest
Log in beside the gear and signed-in Logout last. Support keyboard use, small
screens and existing map/account behaviour.

Results: 3D pitch/building visibility, area labels, Tab, outside-click dismissal
and Escape passed. Escape kept the selected restaurant. Switches also worked
before map initialization. Checks covered reduced motion and widths of
320, 390, 820 and 1440 px, with no page errors. Account/logout responses were
mocked for these checks; no live account changed. The earlier layout summary
also records seven area destinations, Hide/Show labels and no header overlap
between account and management controls from 320–1440 px. Spinny states and
reduced motion were checked.

A later text-size change reduced switch and Logout text to 13px while keeping
touch targets at least 44px. At 390px and 1440px, checks found 48px switch
targets, a 44px Logout target and no dropdown overflow or JavaScript errors.
The first size assertion ran during layout motion; waiting for fonts and layout
to settle fixed the check. Pytest passed **251 tests** and `git diff --check`
passed.

### 3. Location retry and Spinny favicon — 3 December

Expected at this stage: guests and signed-in users could retry location access
from Settings. Show loading and useful failure messages; ignore an old GPS
reply after the user chooses another area. Use the existing transparent 128px
Spinny PNG as the favicon on the map, login and My reviews pages.

Results:

- Chromium checks passed at 1440px for a guest and 390px for a mocked
  signed-in user. Simulated location responses covered denial, retry, loading,
  success, timeout recovery and ignoring old responses. Keyboard activation,
  focus return, switches and signed-in-only Logout passed. No overflow or
  JavaScript errors occurred; the location target was at least 44px.
- All three pages served the same transparent 128×128 Spinny PNG as the source
  asset. The header logo and original icon files were unchanged.
- Pytest passed **314 tests in 0.95s**. JavaScript syntax and whitespace
  checks passed. Artifacts: `/tmp/wswe-settings-location-*`.
- The app was synced through `31cfc29`. After a backup, the existing
  `report_schema.sql` was applied and the local Python app restarted. Reviews
  returned HTTP 200; an unauthenticated reports request correctly returned 401.
  The catalog stayed at 470 restaurants and 2,188 menus. These checks did not
  create account, review or report content.

The Settings location button was removed later; see section 8. These checks
used simulated location responses, not a real user's location.

### 4. Move Manage Restaurant into Settings — 3 December

Expected at this stage: one management button in Settings, below Use my
location. Keep the existing dialog, close Settings before opening it, and
return focus to the gear when the dialog closes. Guests still had access at
this point; later login and voting changes replaced that access rule.

Results: checks at 1440px for a guest and 390px for a mocked signed-in user
passed. The dialog loaded real restaurant rows; keyboard opening, close/Escape,
focus return and a minimum 44px target passed. There was no overflow or browser
error, and no restaurant data changed. Location retry/denial/success/timeout,
old-response handling, switches and favicon checks also passed.

One real UI issue appeared: focus left the dialog when loading disabled its
controls. Explicitly focusing the dialog fixed it. Another check pressed Escape
while loading; the existing busy guard correctly blocked dismissal. Waiting
for loading to finish made that check pass.

Pytest passed **314 tests in 0.86s**; JavaScript syntax and whitespace checks
passed. Artifacts: `/tmp/wswe-manage-settings-*`.

### 5. Prepare Vercel and hosted PostgreSQL — 3 December

The existing suite passed 314 tests. With cloud tests and a disposable
PostgreSQL 16 database, the full run passed **326 tests**. The database owner
was not a superuser, and the existing local application database was unchanged.

Fresh setup loaded 470 restaurants and 2,188 menus. Repeating setup preserved a
deliberate edit. Two separate HTTP processes shared accounts, sessions and
reviews. Tests covered expiry/logout, shared login throttling, menu reports,
admin edits, stale revisions, guest denial including a spoofed localhost
header, cross-origin refusal, Secure cookies and blocked old file writes.

`@vercel/python` 35.0.1 built the Python 3.12 function with app code, web assets,
psycopg and its binary dependency. Setup files, seed data and tests were not in
the deployed function bundle. The first build script reused the input folder
as output and truncated temporary copies. Separate input/work folders fixed
it; repository files were unaffected.

The generated runtime was also called locally against the disposable database.
`/api/map/bootstrap` and `/api/auth/me` returned 200, with 470 catalog entries.
That macOS check used local native psycopg; the deployment bundle had Linux
binaries. JavaScript syntax and whitespace checks passed.

No hosting resources were created during this preparation stage. Actual Neon
setup and Vercel deployment happened later, in section 7.

### 6. Merge teammate picker and login changes — 3 December

Merged `8fbb862`, `1d56143` and `d4bee1a`: nearest-branch selection, unique
restaurant/dish totals, unpriced dishes when no budget is set, and login for
management. The merge kept hosted PostgreSQL support. At this stage,
`app/web.py` kept both login and hosted administrator checks; `web/account.js`
hid the hosted editor from signed-in non-admins. Session-store failures
returned 503. The later voting change replaced the admin-only editing rule.

The full suite passed **339 tests in 4.41s** with `WSWE_TEST_DATABASE_URL`
pointing to a new disposable PostgreSQL 16 database and a non-superuser owner.
Coverage included shared sessions, accounts, reviews, reports, admin writes,
non-admin refusal, seed replay and the picker changes. JavaScript syntax,
whitespace and a Node VM check of account-button visibility passed. That
visibility check covered guest, hosted member, admin, local member and fetch
failure. No browser visual check was performed for this merge.

Read-only checks of the existing Vercel site's bootstrap and auth endpoints
returned 503 before the update was pushed. Online database setup was still
pending at that point. No production data changed during this merge check.

### 7. Neon setup and Vercel deployment — 3 December

Neon CLI 9.12.4 was installed and authenticated. Project
`young-pine-69468084`, branch `production`, was linked. `neon deploy` reported
`No changes — branch production already matches the policy`. Database variables
were saved in ignored `.env.local`; psycopg and the existing accounts were kept.
The Neon and neon-postgres skills were used during that work.

Schema/seed setup was checked on a temporary Neon branch before production.
Production was empty. `npm run db:setup` then reported 470 restaurants,
2,188 branch menus and a 12 MB database. Setup prefers a direct connection;
the running app uses a pooled connection.

Results:

- `npm run build` passed Python compilation, syntax checks for nine browser
  JavaScript files, database schema construction and the seed checksum.
- The full suite passed **342 tests in 5.18s** on disposable PostgreSQL 16 with
  a non-superuser owner. It included query-bearing Vercel URLs, setup URL
  selection and the cloud integration tests.
- Three Neon integration cases passed: seed replay, shared sessions and login
  throttling. The longer two-process HTTP case hit intermittent 503 responses
  and a 30-second timeout from the local machine to Neon. It passed on the
  disposable local database. This initial full Neon pytest run did not pass.
- Both the local app connected to Neon and the deployed site passed catalog,
  budget, spin, signup, session, review, logout and login checks.
  `npm run check:cloud -- https://what-should-we-eat-two.vercel.app` passed all
  its checks, including direct database reads of the password hash and review.
  Temporary verification accounts, sessions and reviews were removed.
- Vercel stored the pooled `DATABASE_URL` as a Production Secret. Deployment
  `72yoh8QvZy2JWXpvANXuPhaHj7C1` reached READY and used Python 3.12 at
  `https://what-should-we-eat-two.vercel.app`.

Problems found and handled:

- Vercel added `?path=...` to rewritten requests. Exact POST route comparisons
  returned 404. Dispatching on the URL path and adding regression tests fixed
  map, auth, management and report routes.
- A test script exported cloud variables into unit tests and used libpq
  connection text where the test guard required a URL. The script was fixed.
  Its failure output exposed a database credential; the production password
  was rotated and local settings refreshed before Vercel was configured.
  The temporary Neon branch and credentials were removed.
- A rerun after an interrupted admin test made an edit that changed nothing.
  Giving the test record a unique name per run made the stale-write check
  meaningful again without weakening its assertion. Port 5174 was busy, so
  the test used 52731 without stopping another application.
- A deployment dry run checked 155 source files and excluded dotenv files.
  Environment precedence and pooled/direct URL selection checks passed.

The domain `blim.in.th` was added to Vercel. At that check, THNIC WHOIS showed
ACTIVE with expiry on 13 May 2027. Vercel required `ns1.vercel-dns.com` and
`ns2.vercel-dns.com`. The user reported saving the change in THNIC, but DNS/HTTPS
were still pending at that point; the vercel.app URL worked. This is a
historical setup result, not a fresh domain check.

### 8. Remove the Settings location button — 3 December

Expected: remove that button and its handlers while keeping My location in
the area dropdown. Check remaining Settings actions, area navigation and tests.

Browser checks passed at 390px and 1440px for removal, switches, Escape,
location retry from the area dropdown and area navigation. No page errors
occurred. JavaScript syntax and whitespace checks passed.

Pytest returned **320 passed, 1 failed**. The failure was
`test_logged_in_users_can_use_manage_restaurant`: POST returned 400. It also
failed on unchanged HEAD in a temporary checkout, so it was not caused by
removing the location button.

### 9. Synchronize voting and deployment — 3 December

Expected: both repositories should have the same commits. Guests cannot manage
restaurants. Signed-in users can propose changes and vote, but one account
cannot apply a change alone. Five distinct votes apply it once. Check existing
sessions, query routing, map, reviews and Settings, and test the new schema
before applying it to production.

Results: the full suite passed **343 tests**, including all four hosted
integration cases on disposable PostgreSQL. Build and whitespace checks
passed. Neon checks covered persistent sessions, throttling, reviews/reports,
five distinct votes, duplicate votes and withdrawal.

Those checks found old proposals with no effective change returning 400 instead
of the expected 409 conflict. The revision check was fixed and tested again
on Neon and in the full suite. Desktop/mobile browser checks passed for
signed-in management, pending proposals, withdrawal and Settings removal.
A test script initially missed the collapsed coordinate fields; opening them
fixed that timeout.

The voting schema update passed on a Neon branch and then production. All
22 existing tables were unchanged, and 470 restaurants / 2,188 menus remained.
Verification did not edit production restaurants.

### 10. Maximum budget only — 3 December

Expected: remove the minimum-budget input and `min_price` from browser
requests. A maximum of 60 includes dishes at 60 or less. Blank/reset means no
budget limit. Negative values show an error. Check filters and spin on desktop
and mobile, plus the existing price-boundary tests and full suite.

Results: Chromium at 1440px and 390px showed one full-width Max budget input
and no minimum field or payload. Filtering/spin at max 60, rejection of negative
values and reset to the original dish count passed with no page errors.
Existing inclusive-price tests include both a 50-baht and a 60-baht dish.

The run passed **339 tests, with 4 skipped, in 5.20s**. Initial collection
needed psycopg from the updated `requirements.txt`; installing the existing
requirements fixed it. The first browser script read `price` instead of the
API's `price_thb`; fixing the script passed at both widths. Build and whitespace
checks passed. Artifacts: `/tmp/wswe-max-budget-check.cjs` and
`/tmp/wswe-max-budget-{1440,390}.png`.

### 11. Review form placement — 4 December 2026

Requested outcome: show the existing restaurant reviews before the user's
rating/comment form and Update/Delete buttons. Keep the heading and aggregate
rating above the reviews.

Result: the render function now places the review list before the form/login
prompt. A nonempty list has 12px of spacing before the form/prompt, and the
HTML references version 3 of both review assets. JavaScript syntax and
`git diff --check` passed. With cloud database variables unset, pytest returned
339 passed and 4 skipped in 3.56s; hosted integration tests were skipped.
The diff was checked for DOM order. No browser visual check or production
deployment was performed for this change.

### 12. Restaurant proposal limit — expected outcomes (7 December)

When one user submits a delete proposal for **1980 Slowbar Coffee**, every
user's refreshed Manage Restaurant list shows that restaurant's Edit and
Delete actions grayed out. Hover, keyboard focus, click and tap show: "There's
an ongoing vote for this restaurant. Resolve it first before making another
proposal, or wait until the request expires." None of those interactions
performs the blocked action. Deleted restaurants with a pending proposal also
have Restore blocked.

A second edit, delete or restore request for the same restaurant is rejected by
the proposal operation, including requests that bypass the browser. A pending
proposal for a different restaurant does not block its actions. Proposals
already pending when the rule is installed remain voteable; competing older
proposals retain the existing behavior where a change that can no longer be
applied is reported as "not used — the restaurant had changed." A completed
proposal does not block a new one.

Results:

- The focused run
  `.venv\Scripts\python.exe -m pytest tests\test_restaurant_admin.py tests\test_manage_login.py tests\test_cloud.py -k "not cloud_setup_has_no_local_database_or_cluster_role_dependency" -q`
  returned **50 passed, 1 deselected**.
- The full run `.venv\Scripts\python.exe -m pytest -q` returned
  **339 passed, 5 skipped, 2 failed in 6.54s**. The seed/manifest check
  failed because `database/seed/catalog.sql` did not match its manifest. The
  review-order test returned `Baan Khun Mon Noodles` before `Aroi Rim Rang`,
  opposite its expected order.
- The opt-in PostgreSQL integration tests, including the new cross-user
  1980 Slowbar Coffee scenario and legacy competing-proposal test, were skipped
  because `WSWE_TEST_DATABASE_URL` was not configured. They were added but not
  executed.
- JavaScript syntax validation could not run because Node was unavailable. No
  manual Docker/browser verification was performed. `git diff --check` on the
  changed task files passed; a broader check reported trailing whitespace in
  the existing modified `PLAN.md`, which was not changed for this task.
- I also confirmed that Ctrl+F5 in the Docker browser made the updated blocking
  behaviors appeared more as expected from the plan.

### 13. Seven-day proposal expiry — expected outcomes (7 December)

In the default-state scenario, one user proposes deleting **1980 Slowbar
Coffee**. Other users' edit/delete actions are blocked while that proposal is
pending. At the seven-day limit it has 4 of 5 votes, so it expires without
being applied, leaves the pending list, and appears in result history as
"not used — 7-day duration limit reached". The restaurant's actions are then
unblocked. A fifth vote arriving at or after the deadline does not apply the
proposal.

Proposals already pending when the expiry change is installed receive a fresh
seven days from migration, even if they were created earlier. Re-running schema
setup does not extend that grace period. Proposals applied or marked outdated
before expiry keep their existing results. Expiry processing is safe to repeat;
an expired proposal cannot receive another vote or be withdrawn as pending.

Results:

- The focused proposal-management tests passed: **55 passed, 8 skipped, 1
  deselected**. The deselected test fails before reaching task code because the
  bundled catalog seed does not match its manifest. The eight PostgreSQL
  integration tests, including the 4/5-vote 1980 Slowbar Coffee expiry and
  migration-window cases, were skipped because no disposable
  `WSWE_TEST_DATABASE_URL` was configured; those database outcomes remain
  unverified.
- The full suite reported **344 passed, 8 skipped, 2 failed**. The failures were
  the catalog seed/manifest mismatch above and the existing newest-first review
  ordering test (`tests/test_reviews.py::test_my_reviews_list_every_restaurant_i_reviewed_newest_first`),
  which also failed when run by itself. Neither failure exercises the expiry
  changes.
- `vercel.json` parsed and the daily cron entry was verified; `git diff --check`
  passed. The application build could not run because npm/Node.js is unavailable.
- I later confirmed that Ctrl+F5 in the Docker browser made the updated
  countdown visible. The seven-day expiry/unblocking behavior were not reported as manually verified.

## User feedback
- User role: A Mahidol University International College student.
- Task attempted: Using the browser on a mobile phone.
- Observation: Found some UIs to not be intuitive (the de-selecting filters aesthetic is hard to see on mobile and one notice was overlapping some map UIs)
- Response: Changed the filter de-selection aesthetic to also show a bolded button border, so it's more noticeable. Added a button to minimize/maximize the blocking notice, so users can now use the UIs that were overlapped.

## What the evidence does not establish

- Prices and business status are not confirmed current. Unknown prices stay
  null. Brand menus remain separate from branch-picker data.
- External map tiles can fail. A passing check does not guarantee uptime.
- Restore recovers restaurants deleted through the editor, with their saved
  menus; it is not a general backup recovery claim.
- Mocked login and simulated location checks do not test a real account or
  permission prompt. Historical `/tmp/` artifacts may not exist on another
  machine; do not claim they are available without checking.

Setup references: [database/README.md](database/README.md) and
[docs/VERCEL.md](docs/VERCEL.md). Collection evidence is under
`../restaurant-dataset/next-release/collections/`.

## Checkpoint update
### Documentation review — 3 December

This edit changes only EVIDENCE.md and PLAN.md. It reorganizes the history,
uses simpler explanations and adds Siriphanaphon's contribution with commit
references. Napat's existing text is kept unchanged and checked against the
original files using Git authorship information.

The local check `env -u WSWE_TEST_DATABASE_URL .venv/bin/python -m pytest -q`
returned **339 passed, 4 skipped in 3.50s**. The four cloud integration cases
were skipped because no disposable database was configured for this run.
This is not a new production or full database-integration check. No application
code, database or deployment was changed. The documents are left local for
review, without a commit or push.

### Merge conflict verification — 8 December 2026

Combined the restored local changes with upstream without removing any
nonblank upstream lines from PLAN.md or EVIDENCE.md. The proposal adapter
and expiry test retain all upstream lines; voter approval runs before expiry.
Both CRON_SECRET and TRUSTED_VOTER_IDS remain documented.

The first pytest run returned 367 passed, 8 skipped and 1 failed: the expiry
test account lacked the newly required voting grant. Adding that grant kept
all existing assertions. The security regression also checks that an unapproved
account cannot trigger pending-list database queries or expiry.

Final check: `env -u WSWE_TEST_DATABASE_URL -u DATABASE_URL -u VERCEL
.venv/bin/python -m pytest -q` returned **368 passed, 8 skipped in 9.47s**.
The eight disposable PostgreSQL integration tests were not run.
`npm run build` passed Python compilation, ten JavaScript syntax checks, schema
loading and the catalog checksum. `git diff --check` passed after removing
trailing spaces from one preserved PLAN.md line. No browser check was run.

## Final status
- What works: Filtering/picking with inclusive maximum budgets and the map/catalog, account and review flows, restaurant proposal/voting and one-pending-proposal protection, Settings/mobile layout, and seven-day proposal expiry are covered by [the picker and catalog checks](#10-maximum-budget-only--3-december), [restaurant proposal checks](#12-restaurant-proposal-limit--expected-outcomes-7-december), [expiry checks](#13-seven-day-proposal-expiry--expected-outcomes-7-december), and [the final pytest/build verification](#merge-conflict-verification--8-december-2026).
- What remains unfinished: We feel that the 'Managing Restaurant' feature is "unfinished". The changes we made fixed some flaws that we showed in the presentation, but it feels still far from a proper system that is mainly driven by users and their vote popularity (users autonomy vs. a robust justifying system). The recent changes also gave us a limitation where users are restricted to 1 proposal per restaurant compared to the previous versions. An implementation that doesn't restrict the users the ability to manage restaurant as a whole would be preferable if we could invent a better plan. 
- What user feedback revealed: That we should also account for mobile users while implementing, for UIs and features to be consistent across PC and mobile.
- What we would improve next: We would improve the interaction of users for managing restaurants. Currently, it takes care of some troubles like duplicate proposals or too many proposals, but we believe that a more "fairer" core experience could be thought of and implemented where the users are allowed to make multiple proposals without obstructing each other. We also still think that some admin accounts could be good to regulate suspicious or unwanted behaviors if the users might be harassing others with the votes, reviews, or reports.
