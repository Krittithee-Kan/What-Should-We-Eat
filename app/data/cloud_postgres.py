"""Direct PostgreSQL transport for hosted deployments; no Docker subprocesses."""
import os
import re

import psycopg
from psycopg.conninfo import conninfo_to_dict


def configured():
    return bool(os.environ.get("DATABASE_URL", "").strip())


def connect(url=None):
    url = url or os.environ.get("DATABASE_URL", "")
    if not url:
        raise OSError("DATABASE_URL is required for the hosted database.")
    # Encrypt remote connections even if the provider's URL omitted sslmode.
    options = conninfo_to_dict(url)
    if options.get("host") not in {"localhost", "127.0.0.1", "::1"}:
        if options.get("sslmode") not in {"verify-ca", "verify-full"}:
            options["sslmode"] = "require"
    options.setdefault("connect_timeout", "10")
    return psycopg.connect(**options, prepare_threshold=None)


def query(statement, parameters=None):
    """Execute one trusted statement, commit writes and return its first column."""
    try:
        with connect() as connection:
            connection.execute("SET LOCAL statement_timeout = '20s'")
            cursor = connection.execute(statement, parameters)
            if cursor.description:
                row = cursor.fetchone()
                return row[0] if row else None
    except (psycopg.Error, OSError, ValueError):
        # Connection strings, SQL and provider errors must not reach HTTP clients.
        raise OSError("The database is temporarily unavailable.") from None


def query_template(statement, parameters):
    """Bind the fixed repositories' psql-style value placeholders with psycopg."""
    statement = re.sub(r":'([a-z_]+)'", r"%(\1)s", statement)
    return query(statement, parameters)
