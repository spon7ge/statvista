"""Apply the odds store schema."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def _statements(sql: str) -> list[str]:
    """Split schema.sql into commands.

    ``cursor.execute`` runs one command. A whole-file execute would apply
    ``CREATE SCHEMA`` and drop the tables that follow it.
    """
    statements: list[str] = []
    current: list[str] = []
    for line in sql.splitlines():
        if line.strip().startswith("--"):
            continue
        current.append(line)
        if line.strip().endswith(";"):
            statement = "\n".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
    tail = "\n".join(current).strip()
    if tail:
        statements.append(tail)
    if not statements:
        raise RuntimeError(f"{_SCHEMA_PATH} has no SQL statements")
    return statements


def init_schema(url: str | None = None) -> None:
    """Apply ``schema.sql``. Safe to re-run.

    ``url`` overrides the configured Postgres DSN so a test database is not
    written through the process-wide engine cache.
    """
    from src.utils.db import _with_psycopg2_driver, postgres_url

    configured = url or postgres_url()
    if not configured:
        raise RuntimeError(
            "Postgres is not configured. Set DATABASE_URL, or POSTGRES_USER, "
            "POSTGRES_PASSWORD, and POSTGRES_DB, before initializing the odds store."
        )
    dsn = _with_psycopg2_driver(configured)
    statements = _statements(_SCHEMA_PATH.read_text(encoding="utf-8"))
    # AUTOCOMMIT: a pooled connection otherwise wraps the script in a
    # transaction that rolls back when the connection is closed.
    engine = create_engine(dsn, isolation_level="AUTOCOMMIT")
    raw = engine.raw_connection()
    try:
        raw.autocommit = True
        cursor = raw.cursor()
        try:
            for statement in statements:
                cursor.execute(statement)
        finally:
            cursor.close()
    finally:
        raw.close()
        engine.dispose()
