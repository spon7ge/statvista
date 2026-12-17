"""Apply the odds store schema."""

from __future__ import annotations

import os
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
    """Apply ``schema.sql``. Safe to re-run against Supabase or local Postgres.

    ``url`` overrides ``SUPABASE_DB_URL`` so a test database is not written
    through the process-wide engine cache.
    """
    dsn = url or os.environ.get("SUPABASE_DB_URL")
    if not dsn:
        raise RuntimeError(
            "SUPABASE_DB_URL is not set. Add it to .env before initializing the odds store."
        )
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
