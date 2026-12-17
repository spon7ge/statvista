-- Book-native odds store. Safe to re-run: every object is created only if missing.
-- This replaces the per-book odds.* tables. Do not add those tables back here.
-- Postgres 15, no extensions. UUID and BRIN are built in.

CREATE SCHEMA IF NOT EXISTS odds;

CREATE TABLE IF NOT EXISTS odds.board_state (
    league TEXT NOT NULL,
    kind TEXT NOT NULL,
    book TEXT NOT NULL,
    scraped_at TIMESTAMPTZ NOT NULL,
    run_id UUID NOT NULL,
    completeness TEXT NOT NULL CHECK (completeness IN ('full', 'partial', 'empty', 'rejected')),
    n_quotes INTEGER NOT NULL,
    n_opened INTEGER NOT NULL,
    n_changed INTEGER NOT NULL,
    n_removed INTEGER NOT NULL,
    redis_ok BOOLEAN NOT NULL,
    duration_ms INTEGER NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (league, kind, book, scraped_at)
);

CREATE TABLE IF NOT EXISTS odds.quote_current (
    quote_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quote_key TEXT UNIQUE NOT NULL,
    league TEXT NOT NULL,
    kind TEXT NOT NULL,
    book TEXT NOT NULL,
    book_event_id TEXT,
    start_time TIMESTAMPTZ,
    home_team TEXT,
    away_team TEXT,
    market_raw TEXT NOT NULL,
    period TEXT,
    subject_name TEXT,
    team TEXT,
    side TEXT NOT NULL,
    line NUMERIC,
    variant TEXT,
    is_main BOOLEAN NOT NULL,
    pricing TEXT NOT NULL,
    price_american INTEGER,
    price_decimal NUMERIC,
    price_prob NUMERIC,
    payout_multiplier NUMERIC,
    stake NUMERIC,
    line_updated_at TIMESTAMPTZ,
    scraped_at TIMESTAMPTZ NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL,
    removed_at TIMESTAMPTZ
);

-- Live reads are one board. Removed rows stay for reopen and are not in this index.
CREATE INDEX IF NOT EXISTS quote_current_live_board_idx
    ON odds.quote_current (league, kind, book)
    WHERE removed_at IS NULL;

CREATE TABLE IF NOT EXISTS odds.quote_history (
    quote_id BIGINT NOT NULL REFERENCES odds.quote_current (quote_id),
    scraped_at TIMESTAMPTZ NOT NULL,
    change_type TEXT NOT NULL CHECK (change_type IN ('open', 'change', 'remove', 'reopen')),
    line NUMERIC,
    is_main BOOLEAN,
    price_american INTEGER,
    price_decimal NUMERIC,
    price_prob NUMERIC,
    payout_multiplier NUMERIC,
    run_id UUID NOT NULL,
    PRIMARY KEY (quote_id, scraped_at)
);

-- History is pruned by age. BRIN matches an append-only scraped_at.
CREATE INDEX IF NOT EXISTS quote_history_scraped_at_brin
    ON odds.quote_history USING BRIN (scraped_at);
