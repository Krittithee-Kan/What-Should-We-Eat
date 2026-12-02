# Deploy with Vercel and PostgreSQL

The repository supports Vercel Functions and a hosted PostgreSQL database.
The user creates the hosting resources and deploys. Running the setup below
does not provision a paid service or deploy the site.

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
If you already have `DATABASE_URL` exported in the shell, that URL is used instead.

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

Copy only the URL, without `psql`, quotes, or backticks. Keep it marked sensitive.
Leave `MAP_DATA_PATH` unset: it selects a file/demo catalog and disables database
management. Do not copy `.env.database`; its Docker credentials and localhost
address belong to your computer.

Then click **Deploy**. For Preview deployments, configure a separate test database
and initialize it the same way; avoid pointing unreviewed previews at production.

## 4. Enable restaurant management for your account

Browsing, filtering, picking, signup, reviews and menu reports use the online
database. Sessions and login throttling persist across function instances.

1. Open the deployed site and sign up for your own account first.
2. In Vercel → Settings → Environment Variables, add `ADMIN_USERNAMES` with that
   exact username, for Production. Multiple administrators can be separated by commas.
3. Redeploy so the new variable takes effect, then log in and open Settings.

Manage Restaurant is available only to those accounts online. If the variable is
unset, nobody has management access. Signing up as another username never grants
management permission. Create and verify your own account **before** adding it to
the allowlist. Local Docker mode retains its localhost-only editor.

## Verify and troubleshoot

- `/api/map/bootstrap` should return `count: 470` immediately after setup.
- Sign up, reload, and confirm the account remains logged in. Save a review and
  check it from another browser session. Logout revokes the session in PostgreSQL.
- HTTP 503 on map/accounts: check `DATABASE_URL`, its Production scope, TLS options,
  that setup completed, and redeploy after changing environment variables.
- API 404: use the repository root and the **Other** preset with this `vercel.json`.
- Management missing: verify the signed-in username is in `ADMIN_USERNAMES` and
  redeploy. Ordinary accounts are intentionally unable to change the catalog.
- Local Docker mode still uses `python database/manage.py start` and
  `python -m app.web` when `DATABASE_URL` is not exported.

Run ordinary tests with `.venv/bin/python -m pytest -q`. The integration tests
require `WSWE_TEST_DATABASE_URL` pointing to a disposable database whose name
starts with `wswe_test_`; they create schemas, accounts, reviews and test edits.
Never set this variable to the production database.

References: [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python),
[Vercel configuration](https://vercel.com/docs/project-configuration/vercel-json),
[Neon connections](https://neon.com/docs/get-started/connect-neon).
