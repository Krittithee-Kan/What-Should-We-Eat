# Deploy with Vercel and PostgreSQL

The repository supports Vercel Functions and a hosted PostgreSQL database.
Neon CLI provisions the declared PostgreSQL service; Vercel hosts the Python
function and static UI. Database setup is an explicit step, never a build hook.

## 1. Create a database

For a personal/non-commercial project, select **Vercel Hobby** and **Neon Free**.
Both have usage limits. See the current [Vercel plan](https://vercel.com/docs/plans/hobby)
and [Neon pricing](https://neon.com/pricing) before choosing a plan.

1. Sign in at [Neon](https://console.neon.tech/) and create a Free project.
2. Use a dedicated database for this app (the default `neondb` in a new project is fine).
3. Open **Connect**, select the database-owner role and turn connection pooling
   **off** to copy the direct PostgreSQL connection string for setup.

This is a normal PostgreSQL connection, so another managed provider also works.
Keep the provider's TLS options in the URL. No Neon Auth or other add-ons are needed.

## 2. Import the schema and restaurants once

In Terminal:

```sh
cd ~/Documents/What-Should-We-Eat
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python database/cloud_setup.py
```

Paste the direct connection string at `Database URL` and press Enter. Input is
hidden and the script does not save it. Do not paste it into chat or commit it.
Setup prefers `DATABASE_URL_UNPOOLED` when present, then `DATABASE_URL`.
The running app uses the pooled `DATABASE_URL`.

For an empty database, setup reports **470 restaurants and 2,188 branch menus**,
matching the bundled snapshot in `database/seed/manifest.json`. It does not copy
accounts, private histories, or additional changes from the Docker database on
your computer. Schema and seed run in one transaction. Repeating setup inserts
missing catalog IDs and preserves existing restaurant edits and accounts.

If you prefer the provider's SQL editor, generate a script locally:

```sh
.venv/bin/python database/cloud_setup.py --write-sql /tmp/wswe-cloud-setup.sql
```

Run that file in the app's dedicated database as its owner. Do not run the raw
Docker `schema.sql` separately: it assumes a local database name and role.

## 3. Configure Vercel

Import `blimmy/What-Should-We-Eat`, branch `main`, with:

| Field | Value |
| --- | --- |
| Root Directory | `./` |
| Application / Framework Preset | **Other** |
| Build Command | No command; leave the override off |
| Output Directory | `web` (set by `vercel.json`) |
| Install Command | Leave the override off; the Python builder installs `requirements.txt` |

Use **Other**, even if automatic detection initially says Python. This app uses
the explicit `api/index.py` HTTP handler and `vercel.json`, rather than a Flask,
Django, or FastAPI entrypoint. Python is pinned to 3.12 in `.python-version`.
Static HTML/CSS/JavaScript is served from `web`; `/api/*` routes to the Python function.

Under **Environment Variables**, add:

| Key | Value | Environment |
| --- | --- | --- |
| `DATABASE_URL` | The PostgreSQL connection string from Neon with pooling **on** | Production |
| `CRON_SECRET` | A long, randomly generated secret used to authorize proposal expiry | Production |
| `TRUSTED_VOTER_IDS` | Comma-separated IDs of existing, owner-approved accounts | Production |

Copy only the URL, without `psql`, quotes, or backticks. Keep it marked sensitive.
Leave `MAP_DATA_PATH` unset: it selects a file/demo catalog and disables database
management. Do not copy `.env.database`; its Docker credentials and localhost
address belong to your computer.

Then click **Deploy**. For Preview deployments, configure a separate test database
and initialize it the same way; avoid pointing unreviewed previews at production.

## 4. Restaurant changes and voting

Only accounts listed in `TRUSTED_VOTER_IDS` can open Manage Restaurant or submit
and confirm menu reports. Adding, editing, deleting or restoring creates a
proposal; it applies only after five different approved accounts vote.
The proposer contributes the first vote. Repeated clicks do not add votes, and
users can withdraw their own vote. A stale proposal cannot overwrite newer data.
Guests can browse but cannot open management or vote. Other signed-in accounts
can still browse, write reviews and read menu reports. `ADMIN_USERNAMES` is not
used. Existing accounts and sessions remain valid.

The voting list defaults to empty: catalog writes stay disabled until the owner
approves contributors. Look up existing accounts with a read-only owner query:

```sql
SELECT id, username FROM public.app_users ORDER BY id;
```

Verify the people behind those accounts before adding their actual IDs to the
environment variable, for example `12,18,27,31,42`. Do not copy these example IDs
or reserve future IDs. Five independent approved contributors are still needed.
Configure each environment separately and redeploy after changing the list.
Local mode uses the same setting. Usernames, JSON fields and public signup
cannot grant this capability.

Before enabling the list on an existing installation, review outstanding
restaurant proposals and menu reports and remove untrusted votes through an
owner-controlled maintenance procedure. Existing votes are not automatically
discarded by this code patch; the database still counts votes already stored.
Keep catalog writes disabled until that review is complete. Revoking an ID
blocks future actions but does not retract that account's historical votes.

For installations created before voting, apply `database/change_schema.sql`
using the direct database-owner connection before deploying this version. It
adds proposal/vote tables and functions, and gives already-pending proposals a
fresh seven-day expiry window without changing catalog or account rows. Repeating
schema setup does not extend that window. Fresh `database/cloud_setup.py` runs
include this schema automatically.

Pending proposals expire after seven days. The app checks deadlines while
loading or acting on proposals, and the local server checks every minute. Vercel
also runs the authenticated expiry endpoint daily. Vercel Hobby schedules can
run within the scheduled hour and are limited to once daily, so the endpoint
keeps inactive deployments tidy while request-time checks enforce the deadline
when the app is used. Set `CRON_SECRET` in the same Vercel environment as
`DATABASE_URL`.

## Verify and troubleshoot

- `/api/map/bootstrap` should return `count: 470` immediately after setup.
- Sign up, reload, and confirm the account remains logged in. Save a review and
  check it from another browser session. Logout revokes the session in PostgreSQL.
- HTTP 503 on map/accounts: check `DATABASE_URL`, its Production scope, TLS options,
  that setup completed, and redeploy after changing environment variables.
- API 404: use the repository root and the **Other** preset with this `vercel.json`.
- Management missing: sign in and check that the account's ID is included in
  `TRUSTED_VOTER_IDS` on the deployed environment. If voting
  returns 503, check that `database/change_schema.sql` has been installed.
- Local Docker mode still uses `python database/manage.py start` and
  `python -m app.web` when `DATABASE_URL` is not exported.

Run ordinary tests with `.venv/bin/python -m pytest -q`. The integration tests
require `WSWE_TEST_DATABASE_URL` pointing to a disposable database whose name
starts with `wswe_test_`; they create schemas, accounts, reviews and test edits.
Never set this variable to the production database.

References: [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python),
[Vercel configuration](https://vercel.com/docs/project-configuration/vercel-json),
[Neon connections](https://neon.com/docs/get-started/connect-neon).

## Security behavior

Vercel and the local Python handler send `Content-Security-Policy:
frame-ancestors 'none'`, `X-Frame-Options: DENY`, and
`X-Content-Type-Options: nosniff`. This CSP only controls framing; it does not
restrict the map's scripts, tiles, workers or images.

HTTP login failures are limited per source address and username, with the same
five-failure / 60-second cooldown. Vercel uses its platform-provided
`X-Vercel-Forwarded-For` header; outside Vercel only the socket peer is trusted.
Missing or malformed platform source headers fail closed. See
[Vercel request headers](https://vercel.com/docs/headers/request-headers).
Do not set `VERCEL` on an Internet-accessible self-hosted server. Additional
proxies require a deliberately configured trusted-proxy policy; arbitrary
forwarding headers are ignored outside Vercel.

Users sharing a source IP and username share a cooldown. Distributed attacks
across many IPs still require platform rate limits or an authentication challenge;
this patch specifically prevents a different source from locking a victim's
account globally. The existing `login_attempts.username` text column stores
hashed source/account keys; no database migration is required. Old username-only
buckets do not block HTTP login after this patch. Login passwords are capped at
128 characters before hashing and hosted auth requests at 4 KiB.

## Neon CLI workflow for this Python app

The repository's `neon.ts` declares PostgreSQL only. Existing Python signup,
sessions, reviews and menu reports store their records in that database; Neon
Managed Auth is not needed. The app retains psycopg 3 and TLS connections.

```sh
npm ci
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
neon init -y --org-id org-small-mountain-68402021 --project-id young-pine-69468084 --branch production --services postgres
neon deploy
npm run build
npm run db:setup
npm start
```

`neon deploy` pulls `DATABASE_URL` and `DATABASE_URL_UNPOOLED` into `.env.local`
(or the existing `.env`). `npm start` and `npm run db:setup` load these files,
with `.env.local` overriding `.env` and existing process variables taking
precedence. No credentials are printed by these commands or included in Git or
the Vercel upload. `npm run build` validates Python compilation, application
JavaScript syntax and the bundled catalog checksum; the existing UI is static
and needs no JavaScript bundler. It does not connect to or mutate a database.

Vercel does not receive local dotenv values automatically. Set the pooled
`DATABASE_URL` as a sensitive Production environment variable in the existing
Vercel project, then deploy production. Keep the direct URL local for explicit
schema setup. Do not configure `MAP_DATA_PATH` for the hosted database.

For isolated integration tests, use a temporary Neon branch and a dedicated
`wswe_test_*` database. Set only `WSWE_TEST_DATABASE_URL` in the test process;
leave `DATABASE_URL` unset so local unit tests do not accidentally use cloud
repositories. Never point integration tests at the production database.

To verify a running deployment using a temporary account and review:

```sh
npm run check:cloud -- https://what-should-we-eat-two.vercel.app
```

Use the deployment's matching Neon environment. The check verifies the catalog,
budget/spin, signup, persisted sessions, reviews across logout/login and the
database rows. It removes its generated account and review afterwards.

## Custom domain

`blim.in.th` is assigned to this Vercel project. Its registrar is THNIC. Set
its nameservers in THNIC to `ns1.vercel-dns.com` and `ns2.vercel-dns.com`, then
run `vercel domains verify blim.in.th`. Vercel manages the zone records and
HTTPS after delegation propagates. The vercel.app production URL stays usable
while DNS is pending.
