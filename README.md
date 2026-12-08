# What Should We Eat?

## Team and purpose
- Members:
  - Krittithee Kanjanapinchote — 6580988 — Krittithee-Kan
  - Siriphanaphon Sirikun — 6680085 — Blimmy
  - Napat Oonsamatham — 6680964 — napat-oon
- Intended users and problem:
  - Who — Mahidol Salaya students choosing a meal, alone or with friends.
  - Why — Today, we ask friends, scroll Google Maps, or go back to the same place again.
    - It is slow — Hundreds of canteens, stalls and shops, and no single list to choose from.
    - Prices are hidden — Menus sit in photos or are missing, so you can’t search by budget.
    - Groups can’t decide — Nobody wants to choose, so everyone waits.

## Core workflow and scope
- Feature 1 — Manage the mapped restaurant catalog: search, add, edit and delete restaurants and branch menus in PostgreSQL. Changes persist and refresh the map and header totals.
- Feature 2 — Filter and pick: choose conditions (price, cuisine and category ) and get one restaurant picked only from the restaurants that match all of them.
- Existing picker behaviour rules:
  - Each restaurant has a menu of at least one dish. Price, cuisine and category belong to each dish, not to the restaurant.
  - Price = the price of that dish for one person, in whole baht.
  - Max budget sets an optional inclusive maximum dish price. For example,
    60 includes dishes priced at 60 baht or less. Leave it blank for all prices.
    Values must be non-negative. Matches update as you type. Invalid budgets
    show an inline error and disable Spin my matches. Reset clears the budget.
  - Cuisine and category are chosen from fixed lists in `app/constants.py`. Each dish has exactly one cuisine and one category.
  - A restaurant matches only if at least one single dish passes all chosen filters by itself.
  - If nothing matches, the app says so and does not pick anything. It never drops a filter to force a result.
  - The user can choose any filters they want: one, several, or none. Filters that are not chosen are ignored.
  - When adding a restaurant: a restaurant name and at least one dish are required; each dish needs a cuisine, a category and a price above or equal to 0. A dish name is optional. Invalid input is rejected and the saved list does not change.
  - A damaged save file does not crash the app; broken entries are skipped and the user is told how many.
- Scope: one computer, local data, no accounts, no online voting and no runtime AI. The original picker supports manual menu entry. The Explore map feature below adds location and distance filters using an imported catalog.

## Architecture
- Python is the single source of truth for filtering, random selection,
  validation, persistence and API response construction.
- `app/logic/` contains application rules and web use cases.
- `app/data/` validates and saves restaurant data.
- `app/web.py` is a thin HTTP adapter over the Python logic.
- `web/` contains browser presentation only: API requests, DOM updates and
  animation. JavaScript does not reimplement application rules.

## Setup, run and test
For Vercel with an online PostgreSQL database, follow
[the deployment guide](docs/VERCEL.md). The local setup below remains available.

### macOS and Linux

Use Python 3.12 and install the test dependencies in a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

To try the map and wheel with the bundled demo catalog (no Docker required):

```sh
MAP_DATA_PATH=data/map_demo.json python -m app.web
```

For the database-backed app, start Docker Desktop, then run:

```sh
python database/manage.py start
python -m app.web
```

Open `http://localhost:5173`. Without `MAP_DATA_PATH`, the app reads PostgreSQL.
A new database starts empty. Import the shared **470 restaurants / 2,188 branch
menus** using [the bundled seed instructions](database/seed/README.md); no external
release is needed for this snapshot. Credentials, backups and raw source archives
remain local. For a separate evidence release, import its accepted base catalog with:

```sh
python database/manage.py import --release /path/to/next-release
```

Later ZIP, collection and area imports are separate steps described in
[database setup](database/README.md). The base import alone does not reproduce
the expanded local catalog. Stop the server before switching catalog modes.
Run `pytest` for the test suite; tests do not require the real database.
The HTTP server uses the Python standard library; hosted PostgreSQL access uses psycopg. The older
`app/sample/restaurants.py` fixture is used by legacy picker tests, not the map.

Manage Restaurant edits names, coordinates, area assignments and branch menus.
Unknown prices may be left blank. Deletion hides the restaurant while retaining
its data and edit history. Use **Restore data** in Manage Restaurant to restore
a restaurant deleted through this editor, including its saved menus.
Existing installations should run
`python database/manage.py start` once to install the management schema.
Management is unavailable when using a file/demo catalog.

### Windows PowerShell

Use Python 3.12 and install the test dependencies in a virtual environment.
Run from the repository root. Create the Python 3.12 environment with `py`,
then install the requirements into it:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

#### Bundled demo catalog

```powershell
$env:MAP_DATA_PATH = "data\map_demo.json"
.\.venv\Scripts\python.exe -m app.web
```

Open `http://localhost:5173`. Press `Ctrl+C` to stop the server. This mode uses
the bundled demo data and does not require Docker.

#### Database-backed app (Docker Desktop)

Install and start Docker Desktop for Windows using the
[official installation guide](https://docs.docker.com/desktop/setup/install/windows-install/),
including its Windows and WSL 2 prerequisites. Restart PowerShell after
installation, then verify Docker is running:

```powershell
docker --version
docker compose version
```

From the repository root, start PostgreSQL and install the app's schemas:

```powershell
.\.venv\Scripts\python.exe database\manage.py start
```

The first start creates the local `.env.database` credentials and an empty
database. To populate it with the bundled snapshot (470 restaurants and 2,188
branch menu items), run this once from the repository root. `cmd.exe` handles
the SQL file's `<` input redirection for PowerShell:

```powershell
cmd.exe /d /s /c "docker compose --env-file .env.database -f compose.database.yaml exec -T db psql -X -v ON_ERROR_STOP=1 -U wswe_owner -d what_should_we_eat < database\seed\catalog.sql"
```

Check the loaded counts, then start the app in database mode:

```powershell
.\.venv\Scripts\python.exe database\manage.py status
Remove-Item Env:MAP_DATA_PATH -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m app.web
```

Open `http://localhost:5173` and check that restaurant markers and catalog
totals load; then try a filter and **Spin my matches**. Press `Ctrl+C` to stop
the app, then stop PostgreSQL while keeping its data:

```powershell
.\.venv\Scripts\python.exe database\manage.py stop
```

Do not use `docker compose down -v`; it deletes the database volume.

## Reused work and limitations
- Libraries, starter templates, code and assets: pytest (testing), Python's
  built-in HTTP server, MapLibre GL JS (map presentation), OpenFreeMap basemap,
  attributed OpenStreetMap data, and browser-native HTML, CSS and JavaScript.
- Known limitations: map tiles require internet access; restaurant coverage is
  incomplete, and listed menus/prices do not establish current availability.

## Explore map

Open [What Should We Eat?](http://localhost:5173/). The map is now the home page;
the previous `/map.html` URL redirects here. The
view includes 3D buildings, local restaurant markers, the dish wheel, original
Cuisine / Dish type chips, Spin my matches and Surprise me,
a labeled current-location pin and a direct Google Maps link. Restaurant pins
are muted until a filter is selected; matching places then stand out. Spin still
reveals a meal and zooms to its restaurant. No route preview or travel modes.

The Go to area dropdown moves the camera to seven named discovery areas without
changing filters. Floating labels identify those places; The Fourth and Salaya
One have separate labels because they are separate locations. My location is in
the same menu. Spinny artwork responds to searching, spinning and meal results.

The default catalog comes from PostgreSQL. The optional bundled demo has 10
mapped places with unknown menus and 2 clearly labeled fictional stalls for
testing menus/prices and shared locations. Use `MAP_DATA_PATH` to select a JSON
or SQLite catalog instead. Eight multi-select area groups can be supplied per record.
See [data format, import validation and area groups](docs/MAP_DATA.md)
and [attribution/licenses](data/SOURCES.md). The old standalone picker page has been retired; its Python matching and
selection logic is reused by the map wheel.
