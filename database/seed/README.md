# Shared restaurant data

Snapshot: 2026-12-02. **470 restaurants and 2,188 branch menu items**, including
702 unknown prices. There are also 125 separate brand menu rows; 111 are displayed
at mapped branches and are not counted as branch menus or picker candidates.

Start Docker, then run from the repository root:

```sh
python3 database/manage.py start
docker compose --env-file .env.database -f compose.database.yaml exec -T db \
  psql -X -v ON_ERROR_STOP=1 -U wswe_owner -d what_should_we_eat \
  < database/seed/catalog.sql
python3 -m app.web
```

Open http://localhost:5173. No external source release is needed for this snapshot.
The SQL runs atomically and inserts missing IDs only. Repeating it preserves
existing rows and edits; it does not reset or overwrite an existing database.
The stated counts are for an empty database loaded with this snapshot.

The Fourth Salaya has 45 restaurants. Salaya One is a separate place: its five
restaurants are assigned to Soi Tang Sin & dormitories (29 restaurants total).
The stable internal ID `fourth_one` now means The Fourth Salaya only.

The export includes names, coordinates, menus, area assignments and compact public
source/price metadata. It excludes account data, credentials, local paths, backups,
raw pages/images, original ZIP archives and private edit/import history.
`manifest.json` records table counts and the SQL SHA-256.

Names/prices are source observations, not guarantees of current operation or
current prices. Unknown prices stay null; starting and promotional prices retain
their qualifiers. Some observations are historical. Brand availability is not
asserted for branches. Keep [source attribution](../SOURCES.md) and the bundled
[ODbL notice](../../data/licenses/ODbL-1.0.txt) when sharing this data; individual
source records retain their own license/reuse metadata.

To refresh the shared snapshot from the active local database, run
`python3 database/export_seed.py`. Review the resulting diff and verify it in a
clean temporary database before publishing. The exporter retains historical
source dates and evidence status while excluding private/raw audit content.
