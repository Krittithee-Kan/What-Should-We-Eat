"""Initialize a dedicated hosted PostgreSQL database; never runs during deploy."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import psycopg
from app.data.cloud_postgres import connect

HERE = ROOT / "database"
SCHEMAS = ("schema.sql", "bulk_schema.sql", "management.sql", "auth_schema.sql",
           "review_schema.sql", "report_schema.sql", "change_schema.sql", "cloud_schema.sql")


def schema_sql():
    chunks = []
    for name in SCHEMAS:
        content = (HERE / name).read_text()
        if name == "schema.sql":
            # Managed providers supply the database and owner; do not create
            # cluster-wide roles or assume the local Docker database name.
            content = re.sub(
                r"DO \$\$ BEGIN\n  IF NOT EXISTS \(SELECT 1 FROM pg_roles.*?END \$\$;\n",
                "", content, flags=re.DOTALL)
            content = content.replace("GRANT CONNECT ON DATABASE what_should_we_eat TO wswe_app;", "")
        content = content.replace("TO wswe_app", "TO CURRENT_USER")
        content = re.sub(r"^(BEGIN|COMMIT);\s*$", "", content, flags=re.MULTILINE)
        chunks.append(content)
    return "\n".join(chunks)


def seed_sql():
    seed = (HERE / "seed/catalog.sql").read_bytes()
    manifest = json.loads((HERE / "seed/manifest.json").read_text())
    if hashlib.sha256(seed).hexdigest() != manifest["files"]["catalog.sql"]:
        raise ValueError("Bundled seed does not match its manifest.")
    return re.sub(r"^(BEGIN|COMMIT);\s*$", "", seed.decode(), flags=re.MULTILINE)


def initialize(url):
    # All schema and seed work commits together, and reruns preserve user edits.
    with connect(url) as connection:
        connection.execute("SET LOCAL statement_timeout = '120s'")
        connection.execute("SELECT pg_advisory_xact_lock(684170305)")
        connection.execute(schema_sql(), prepare=False)
        connection.execute(seed_sql(), prepare=False)
        return connection.execute("""SELECT
            (SELECT count(*) FROM public.restaurants),
            (SELECT count(*) FROM public.menu_items),
            pg_size_pretty(pg_database_size(current_database()))""").fetchone()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-sql", type=Path,
                        help="Write the setup SQL for a provider SQL editor instead of connecting")
    args = parser.parse_args()
    if args.write_sql:
        args.write_sql.write_text("BEGIN;\n" + schema_sql() + "\n" + seed_sql() + "\nCOMMIT;\n")
        print("Wrote schema and bundled catalog SQL to", args.write_sql)
        return
    url = os.environ.get("DATABASE_URL_UNPOOLED") or os.environ.get("DATABASE_URL")
    if not url:
        print("Use a dedicated database for this app. Paste its DIRECT PostgreSQL URL below.")
        url = getpass.getpass("Database URL (hidden; not saved): ").strip()
    try:
        restaurants, menus, size = initialize(url)
    except (psycopg.Error, OSError, ValueError):
        print("Setup failed. Check the URL, network and database-owner permissions. "
              "The setup transaction was rolled back.", file=sys.stderr)
        raise SystemExit(1) from None
    print(f"Ready: {restaurants} restaurants, {menus} branch menus; database size {size}.")


if __name__ == "__main__":
    main()
