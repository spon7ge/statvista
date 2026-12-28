# statvista API

FastAPI backend for the statvista dashboard. **All endpoints read from Postgres only** — no NBA API or Odds API calls are made in this service.

## Setup

```bash
cd backend
pip install -r requirements.txt
```

Ensure repo-root `.env` has `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`.

## Run

```bash
# from repo root — root must be on PYTHONPATH so `src.scrapers` imports work
PYTHONPATH=.:backend uvicorn app.main:app --reload --port 8000
```

WNBA game detail may call ESPN + RotoWire for scheduled projected starters.

- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/health

## Architecture

`app.main` owns application configuration (CORS and exception handlers) and mounts
`app.api.router.api_router` at `/api`. The central router assembles health and the
domain routers in a single place:

```text
app/
├── api/
│   ├── router.py        # combines health and domain routers
│   ├── deps.py          # shared request dependencies
│   └── routes/health.py # health endpoint
├── domains/
│   ├── betting/
│   ├── mlb/
│   ├── research/
│   └── wnba/
├── providers/           # upstream API clients and adapters
├── schemas/             # shared Pydantic models used by multiple domains
└── core/                # configuration, errors, and database helpers
```

## Dashboard read path

FastAPI serves the React app from Postgres only (no live NBA/odds calls at request time):

| UI | Endpoint | Table |
|----|----------|-------|
| Research / historical | `GET /api/games/{date}/slate` | games + gold props |

## Endpoints

### Core

| Route | Source table | Description |
|-------|--------------|-------------|
| `GET /api/player/{id}` | silver + gold | Profile, game log, and rolling stats |
| `GET /api/games/{date}` | `silver.silver_games` | Schedule for a date |
| `GET /api/games/today` | `silver.silver_games` | Today's schedule |

### Slate / lines / context

| Route | Source table | Description |
|-------|--------------|-------------|
| `GET /api/props` | `gold.gold_prop_history` | Prop lines + rolling context |
| `GET /api/games/{date}/props` | `gold.gold_prop_history` | Props for a slate date |
| `GET /api/games/{date}/slate` | multiple | Games + props bundle |
| `GET /api/games/{date}/with-props` | silver + gold | Games grouped with prop lines |
| `GET /api/slates/{book}` | `silver.silver_props` | Latest lines for a DFS book |
| `GET /api/matchups/{date}` | `gold.gold_matchup_features` | Rest, pace, opponent def context |

### Discovery

| Route | Source table | Description |
|-------|--------------|-------------|
| `GET /api/players?q=` | `silver.silver_players` | Player search |
| `GET /api/health` | Postgres ping | Liveness + DB connectivity |

## Query parameters

**`/api/props`**

- `date`, `bookmaker`, `market`, `source`, `side`, `player_id`, `limit`

**`/api/player/{id}`**

- `recent_n` — number of recent games (default 10)

Research routes no longer attach ML predictions.

## Frontend dev

With the API running on port 8000, start the React app from `frontend/`:

```bash
npm run dev
```

Vite proxies `/api` requests to the backend.

## Odds store

Odds quotes live in the `odds` schema (`src/odds/store/schema.sql`), not the old per-book tables. Apply it once against Postgres. Safe to re-run:

```bash
PYTHONPATH=. python -m src.odds.store init
```

The command reads `DATABASE_URL` or `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`. A new local Postgres container applies the same file on first boot.

Local odds loop, once Redis is up:

```bash
docker compose up -d redis
PYTHONPATH=. uvicorn src.odds_api.app:app --port 8100 --reload
```

Then start the backend as usual. A host PrizePicks run publishes when `.env` sets `REDIS_URL` and `ODDS_INGEST_ENABLED=1`. Pulled lines leave the board on the next scrape, and a board from before 06:00 America/New_York is not served.

## Season logs

NBA and WNBA game logs for player pages and prop boards live in `data/cache/season_logs/`. A nightly job re-pulls the current season and writes `{league}.json`, then `{league}_ranks.json`. Last season is `{league}_prev.json`, fetched only when that file is missing or its season label does not match. The API only reads those files. It merges `{league}_prev.json` into `player_base_prev` when that file has rows, and otherwise keeps the copy inside `{league}.json`. Scheduled game pages and team previews take season averages and ranks from `{league}_ranks.json`. ESPN still supplies the roster: name, jersey, position, headshot, and player id. `GET /api/nba/games/{espn_event_id}/players` uses that roster plus the ranks file for season and advanced numbers, and the log file for L5, L10, last game, record, and points allowed. `GET /api/nba/props/board` accepts `game_id` (an ESPN event id; a malformed value is 422) and adds L10 hit counts, the last ten games, and the opponent's points-allowed and pace ranks. Quote collection and the finished board are reused for 30 seconds per book. `GET /api/nba/players/{player_slug}/logs` reads that same cache for one player (`luka-doncic` is the match key with spaces as hyphens) and 404s when the cache has no such player. `GET /api/nba/quotes/closing?date=YYYY-MM-DD` returns the odds API closing lines for that slate. A down odds API is an empty list, not a 502. The game detail response includes `line_score` from the ESPN summary when the game has one. A missing or unreadable ranks file leaves those stats blank. A missing log file returns the roster with `warnings: ["season_logs_missing"]`. A file older than 36 hours logs a warning at most once an hour. `season_logs_status(league)` returns `fetched_at`, `age_hours`, and per-dataset `rows`.

A pull that fails, or that returns no player rows for a season type that already had some, leaves the previous file in place.

stats.nba.com often blocks cloud and datacenter IPs. Run the job on your own machine (or in the `stats` container on that machine), not from a hosted runner.

```bash
PYTHONPATH=backend:. python -m app.jobs.refresh_season_logs --league all
```

The same job also writes official NBA advanced regular-season stats for player profiles to `nba_advanced_seasons.json`. The first run backfills every season since 1996-97; later runs refresh the current and previous seasons. A failed pull keeps the last good data. To refresh only these stats:

```bash
PYTHONPATH=backend:. python -m app.jobs.refresh_nba_advanced
```

Rebuild ranks from the logs already on disk, without calling stats.nba.com. Run it from the same directory the API uses (`backend/` for the server on port 8001):

```bash
PYTHONPATH=..:. python -m app.jobs.build_season_ranks --league all
```

`--league` is `nba`, `wnba`, or `all`. `--force-prev` re-pulls last season. In Docker the same command is the `stats` service: `SEASON_LOGS_RUN_AT` (default `03:00`), `SEASON_LOGS_TZ` (default `America/Los_Angeles`), and `SEASON_LOGS_LEAGUES` (default `all`). See `docker/README.md`.

NFL uses the same cache directory, refreshed once a week instead of every night. The job downloads every nflverse table for the current season and the season before it (`nfl/` and `nfl_prev/` parquet files, plus `nfl.json` and `nfl_prev.json`). Lookup tables that have no season (teams, players, contracts, trades, ids, rankings) are only in the current directory. A failed or unexpectedly empty table leaves the last good files in place. A 404, or a season nflverse has not released for that table, is stored as an empty table. Postseason stats before the playoffs and participation for the current season are the usual cases. If that same season already had rows, the refresh still keeps the last good files. A file older than ten days logs a warning. The stats container runs this on `SEASON_LOGS_NFL_WEEKDAY` (default `tue`) at `SEASON_LOGS_RUN_AT`, and on startup when `nfl.json` is missing or older than seven days.

```bash
PYTHONPATH=backend:. python -m app.jobs.refresh_nfl_logs
```

## Integration tests (API ↔ Postgres)

`backend/tests/integration/` starts ephemeral Postgres 15 via Testcontainers and hits `GET /api/mlb/props/board` against real `odds.*` tables. Docker must be running.

From repo root:

```bash
pip install -r backend/requirements-dev.txt
PYTHONPATH=backend python -m pytest backend/tests/integration/ -v
```

Skip them (unit tests only):

```bash
PYTHONPATH=backend python -m pytest backend/tests/ -m "not integration" -q
```

If Docker is not running, integration tests skip; unit tests still pass.
