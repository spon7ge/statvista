import math
import os
import re
from datetime import date, datetime, timezone
from functools import lru_cache
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from psycopg2.extras import execute_values
from sqlalchemy import create_engine, text

load_dotenv()

_POSTGRES_MISSING = (
    "Postgres is not configured. Set DATABASE_URL, or POSTGRES_USER, "
    "POSTGRES_PASSWORD, and POSTGRES_DB."
)


def _with_psycopg2_driver(url: str) -> str:
    """Force the installed psycopg2 driver. A bare postgresql:// URL selects psycopg v3."""
    if url.startswith("postgresql+psycopg2://"):
        return url
    for prefix in ("postgresql+psycopg://", "postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix) :]
    return url


def postgres_url() -> str | None:
    """Direct Postgres DSN. ``DATABASE_URL`` wins; otherwise build it from POSTGRES_*.

    Host scrapers use ``127.0.0.1`` and ``POSTGRES_PORT`` from ``.env``.
    Containers set ``POSTGRES_HOST=postgres`` and ``POSTGRES_PORT=5432``.
    """
    explicit = os.environ.get("DATABASE_URL", "").strip()
    if explicit:
        return _libpq_url(explicit)
    user = os.environ.get("POSTGRES_USER", "").strip()
    database = os.environ.get("POSTGRES_DB", "").strip()
    if not user or not database or "POSTGRES_PASSWORD" not in os.environ:
        return None
    host = os.environ.get("POSTGRES_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = os.environ.get("POSTGRES_PORT", "5432").strip() or "5432"
    if not port.isdigit():
        raise RuntimeError(f"POSTGRES_PORT must be an integer, got {port!r}")
    password = quote_plus(os.environ["POSTGRES_PASSWORD"])
    return (
        "postgresql://"
        f"{quote_plus(user)}:{password}@{host}:{port}/{quote_plus(database)}"
    )


def _libpq_url(url: str) -> str:
    """URL accepted by psycopg2.connect. SQLAlchemy gets the driver in get_engine."""
    for prefix in ("postgresql+psycopg2://", "postgresql+psycopg://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql://" + url[len(prefix) :]
    return url


# ── SQLAlchemy engine (direct Postgres wire) ──────────────────────────────────

@lru_cache(maxsize=4)
def get_engine(pool_size: int | None = None, statement_timeout_ms: int | None = None):
    """Return a SQLAlchemy engine for the configured Postgres database.

    The odds API passes a pool of 3 and a 3s statement timeout. Scrapers keep
    the default pool so that timeout does not apply to their writes.
    """
    url = postgres_url()
    if not url:
        raise RuntimeError(_POSTGRES_MISSING)
    kwargs: dict = {"pool_pre_ping": True}
    if pool_size is not None:
        kwargs["pool_size"] = pool_size
        kwargs["max_overflow"] = 0
    if statement_timeout_ms is not None:
        timeout = int(statement_timeout_ms)
        kwargs["connect_args"] = {"options": f"-c statement_timeout={timeout}"}
    return create_engine(_with_psycopg2_driver(url), **kwargs)


# Conflict column defaults for raw.* (and other) upsert targets.
_RAW_CONFLICT_COLS: dict[str, list[str]] = {
    # NBA game-log tables (GameLogs.fetch)
    "nba_player_base":     ["game_id", "player_id"],
    "nba_player_adv":      ["game_id", "player_id"],
    "nba_team_base":       ["game_id", "team_id"],
    "nba_team_adv":        ["game_id", "team_id"],
    "nba_player_tracking": ["game_id", "player_id"],
    # WNBA game-log tables
    "wnba_player_base": ["game_id", "player_id"],
    "wnba_player_adv":  ["game_id", "player_id"],
    "wnba_team_base":   ["game_id", "team_id"],
    "wnba_team_adv":    ["game_id", "team_id"],
    "wnba_start_positions": ["game_id", "player_id"],
    # play-by-play
    "pbp": ["game_id", "action_id"],
    # prop-line tables
    "nba_props_dfs": ["bookmaker", "category", "name", "over_under", "commence_time"],
    "nba_props_us":  ["bookmaker", "category", "name", "over_under", "commence_time"],
    "wnba_props_dfs": ["bookmaker", "category", "name", "over_under", "commence_time", "data_pulled_at", "line"],
    "wnba_props_us":  ["bookmaker", "category", "name", "over_under", "commence_time", "data_pulled_at", "line"],
    # silver
    "nba_player_gamelogs": ["game_id", "player_id"],
    "wnba_player_gamelogs": ["game_id", "player_id"],
    # gold / ml
    "nba_player_min_model": ["game_id", "player_id"],
    "nba_player_ppm_model": ["game_id", "player_id"],
    "nba_player_apm_model": ["game_id", "player_id"],
    "nba_player_rpm_model": ["game_id", "player_id"],
    "wnba_player_min_model": ["game_id", "player_id"],
    "wnba_player_ppm_model": ["game_id", "player_id"],
    "wnba_player_apm_model": ["game_id", "player_id"],
    "wnba_player_rpm_model": ["game_id", "player_id"],
    # legacy unprefixed gold names (pre-league split)
    "player_min_model": ["game_id", "player_id"],
    "player_ppm_model": ["game_id", "player_id"],
    "player_apm_model": ["game_id", "player_id"],
    "player_rpm_model": ["game_id", "player_id"],
    "predictions": ["prop", "game_id", "player_id"],
    # live prop predictions (per-league tables)
    "nba_live_prop_predictions":  ["run_at", "game_date", "player_name", "market", "bookmaker"],
    "wnba_live_prop_predictions": ["run_at", "game_date", "player_name", "market", "bookmaker"],
    # live multi-leg parlays (per-league tables)
    "nba_live_slates":  ["run_at", "game_date", "bookmaker", "n_legs"],
    "wnba_live_slates": ["run_at", "game_date", "bookmaker", "n_legs"],
    # graded live props (per-league tables)
    "nba_live_prop_grades":  ["run_at", "game_date", "player_name", "market", "bookmaker"],
    "wnba_live_prop_grades": ["run_at", "game_date", "player_name", "market", "bookmaker"],
}


def _normalize_col(name: str) -> str:
    """SCREAMING_SNAKE or camelCase → postgres snake_case (``gameId`` → ``game_id``)."""
    if "_" in name:
        return name.lower()
    s = re.sub(
        r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])",
        "_",
        name,
    ).lower()
    # NBA stats: FG3M/FG3A → fg3m/fg3a (not fg3_m/fg3_a)
    return re.sub(r"(\d)_([a-z])", r"\1\2", s)


def _clean_val(v):
    """Convert pandas NA / numpy sentinels to JSON-safe Python values."""
    # Preserve psycopg2 Json wrappers for JSONB columns (e.g. live_slates.parlays).
    try:
        from psycopg2.extras import Json as _PgJson
        if isinstance(v, _PgJson):
            return v
    except ImportError:
        pass
    if v is pd.NaT or v is pd.NA:
        return None
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, (np.integer, int)) and not isinstance(v, bool):
        return int(v)
    if isinstance(v, (np.floating, float)):
        fv = float(v)
        if math.isnan(fv):
            return None
        # Whole-number floats → int (player_id / team_id must not be "203827.0").
        if fv == int(fv):
            return int(fv)
        return fv
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return v


def _df_to_tuples(df: pd.DataFrame) -> tuple[list[str], list[tuple]]:
    """Convert a prepared DataFrame to column names + row tuples (faster than to_dict)."""
    cols = list(df.columns)
    rows = [
        tuple(_clean_val(v) for v in row)
        for row in df.itertuples(index=False, name=None)
    ]
    return cols, rows


def _upsert_df_postgres(
    table: str,
    rows: list[tuple],
    schema: str,
    conflict_cols: list[str],
    cols: list[str],
    batch_size: int,
) -> None:
    col_list = ", ".join(f'"{c}"' for c in cols)
    conflict = ", ".join(f'"{c}"' for c in conflict_cols)
    update_cols = [c for c in cols if c not in conflict_cols]
    updates = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in update_cols)

    sql = (
        f"INSERT INTO {schema}.{table} ({col_list}) VALUES %s "
        f"ON CONFLICT ({conflict}) DO UPDATE SET {updates}"
    )

    engine = get_engine()
    conn = engine.raw_connection()
    try:
        cur = conn.cursor()
        cur.execute(f"SET statement_timeout = {_UPSERT_STATEMENT_TIMEOUT_MS}")
        total = len(rows)
        for i in range(0, total, batch_size):
            batch = rows[i : i + batch_size]
            execute_values(cur, sql, batch, page_size=len(batch))
            done = min(i + batch_size, total)
            if done == total or done % (batch_size * 5) == 0:
                print(f"    … {done:,}/{total:,} rows", flush=True)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


# Role default on the hosted database is 2 minutes. A 2,000-row conflict
# update is ~20s when the server is quiet and ran past that cap after the
# other game-log upserts, which aborted the whole load.
_UPSERT_STATEMENT_TIMEOUT_MS = 600_000


# Conflict columns that may be NULL in snapshot unique indexes (NULLS NOT DISTINCT).
# Moneyline team rows use points=NULL; dropping them would strip all ML quotes.
_NULLABLE_UPSERT_CONFLICT_COLS = frozenset({"points", "line_score", "event_id"})


def upsert_df(
    table: str,
    df: pd.DataFrame,
    schema: str = "raw",
    conflict_cols: list[str] | None = None,
    batch_size: int = 2000,
    *,
    lineage_col: str | None = "fetched_at",
) -> None:
    """Upsert a DataFrame into a Postgres table.

    - Column names are normalized to Postgres snake_case (``GAME_ID``, ``gameId`` → ``game_id``).
    - A lineage timestamp column (default ``fetched_at``) is stamped on every row.
    - NaN / NaT become NULL.
    - Rows are sent in batches of ``batch_size`` via ``execute_values``.
    - A missing database URL or a failed write is raised. There is no REST fallback.

    The table must already exist (run scripts/migrations/001_raw_gamelogs.sql).
    Unknown DataFrame columns that have no matching table column are silently
    ignored by Postgres if they are not in the INSERT list — but the INSERT list
    is built from the DataFrame, so the table must contain every column in the
    DataFrame.  Any extra columns in the *table* that are absent from the
    DataFrame will just keep their existing value (DO UPDATE only touches
    columns present in the INSERT).
    """
    if df.empty:
        return

    if conflict_cols is None:
        conflict_cols = _RAW_CONFLICT_COLS.get(table)
        if conflict_cols is None:
            raise ValueError(
                f"No default conflict_cols known for table '{table}'. "
                "Pass them explicitly via conflict_cols=."
            )

    df = df.copy()
    df.columns = [_normalize_col(c) for c in df.columns]
    if lineage_col:
        df[lineage_col] = datetime.now(timezone.utc)

    pk_cols = [c for c in conflict_cols if c in df.columns]
    if pk_cols:
        before = len(df)
        # Conflict keys may be NULL under NULLS NOT DISTINCT (e.g. moneyline
        # ``points``). Only drop rows missing required non-null identity cols.
        required_pk = [
            c for c in pk_cols if c not in _NULLABLE_UPSERT_CONFLICT_COLS
        ]
        if required_pk:
            df = df.dropna(subset=required_pk)
        dropped = before - len(df)
        if dropped:
            print(f"  → dropped {dropped} row(s) with null PK ({', '.join(required_pk)})")

    aligned = _align_df_to_table(df, schema=schema, table=table)
    cols, rows = _df_to_tuples(aligned)
    _upsert_df_postgres(table, rows, schema, conflict_cols, cols, batch_size)
    print(f"  ✓ {schema}.{table} — {len(rows):,} rows upserted (postgres)") 


@lru_cache(maxsize=32)
def _table_columns(schema: str, table: str) -> frozenset[str]:
    q = """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = %(schema)s AND table_name = %(table)s
    """
    cols = pd.read_sql(q, get_engine(), params={"schema": schema, "table": table})[
        "column_name"
    ]
    return frozenset(cols.astype(str).str.lower())


def _align_df_to_table(
    df: pd.DataFrame,
    *,
    schema: str,
    table: str,
) -> pd.DataFrame:
    """Keep only columns that exist in the target table (snake_case names)."""
    table_cols = _table_columns(schema, table)
    if not table_cols:
        raise RuntimeError(
            f"No columns found for {schema}.{table} — "
            "table is missing or migration was not applied. "
            "Check information_schema / run the matching db/migrations/*.sql."
        )
    out = df.copy()
    out.columns = [_normalize_col(c) for c in out.columns]
    keep = [c for c in out.columns if c in table_cols]
    extra = sorted(set(out.columns) - table_cols)
    if extra:
        print(f"  → dropping {len(extra)} column(s) not in {schema}.{table}: {extra[:8]}{'…' if len(extra) > 8 else ''}")
    return out[keep]


def read_df(
    table: str,
    schema: str = "raw",
    *,
    where: str | None = None,
    params: dict | list | tuple | None = None,
) -> pd.DataFrame:
    """Read a Postgres table into a DataFrame."""
    q = f'SELECT * FROM "{schema}"."{table}"'
    if where:
        q += f" WHERE {where}"
    return pd.read_sql(q, get_engine(), params=params)


def read_df_streamed(
    table: str,
    schema: str = "raw",
    *,
    where: str | None = None,
    params: dict | None = None,
    chunksize: int = 10_000,
    statement_timeout_ms: int = 120_000,
) -> pd.DataFrame:
    """Server-side streamed table read (named cursor via ``stream_results``).

    Unlike plain ``pd.read_sql(..., chunksize=...)`` on an engine (which often
    still buffers the full result in psycopg2), this opens a connection with
    ``stream_results=True`` so Postgres sends rows incrementally.

    Prefer the **session** pooler / direct port (5432) for bulk pulls — the
    transaction pooler (6543) can misbehave with long streamed reads and
    ``SET LOCAL`` session settings.

    ``where`` should use SQLAlchemy bind syntax (``:season``), not ``%(season)s``.
    """
    q = f'SELECT * FROM "{schema}"."{table}"'
    if where:
        q += f" WHERE {where}"

    frames: list[pd.DataFrame] = []
    # Set timeout *before* enabling stream_results — otherwise psycopg2 wraps
    # SET LOCAL in DECLARE ... CURSOR FOR SET LOCAL ..., which is a syntax error.
    with get_engine().connect() as conn:
        if statement_timeout_ms and statement_timeout_ms > 0:
            conn.execute(text(f"SET LOCAL statement_timeout = {int(statement_timeout_ms)}"))
        streamed = conn.execution_options(stream_results=True)
        for chunk in pd.read_sql(text(q), streamed, params=params or {}, chunksize=chunksize):
            frames.append(chunk)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


if __name__ == "__main__":
    with get_engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    print("Postgres connection ok")