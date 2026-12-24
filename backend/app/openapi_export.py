"""Export FastAPI OpenAPI schema to a stable JSON file for frontend codegen."""

from __future__ import annotations

import json
from pathlib import Path

from app.main import app

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "frontend" / "openapi.json"

# Paths used by frontend/src/lib/api.ts fetch helpers (with /api prefix as mounted).
REQUIRED_WNBA_PATHS = (
    "/api/wnba/scoreboard/today",
    "/api/wnba/games/{espn_event_id}",
    "/api/wnba/games/{espn_event_id}/kalshi-prediction",
    "/api/wnba/games/{espn_event_id}/team-preview",
    "/api/wnba/odds/today",
    "/api/wnba/props/today",
    "/api/wnba/props/board",
    "/api/wnba/props/game/{espn_event_id}",
)

REQUIRED_MLB_PATHS = (
    "/api/mlb/scoreboard/today",
    "/api/mlb/scoreboard",
    "/api/mlb/odds/today",
    "/api/mlb/odds/lines",
    "/api/mlb/games/{game_pk}",
    "/api/mlb/games/{game_pk}/kalshi-prediction",
    "/api/mlb/lineups",
    "/api/mlb/lineups/matchup",
    "/api/mlb/props/today",
    "/api/mlb/props/board",
    "/api/mlb/props/game/{game_pk}",
    "/api/mlb/games/{game_pk}/team-preview",
)

REQUIRED_NBA_PATHS = (
    "/api/nba/scoreboard/today",
    "/api/nba/scoreboard",
    "/api/nba/games/{espn_event_id}",
    "/api/nba/games/{espn_event_id}/kalshi-prediction",
    "/api/nba/games/{espn_event_id}/team-preview",
    "/api/nba/games/{espn_event_id}/players",
    "/api/nba/players/{player_slug}/logs",
    "/api/nba/players/{player_slug}/profile",
    "/api/nba/odds/today",
    "/api/nba/odds/lines",
    "/api/nba/props/board",
    "/api/nba/quotes/closing",
    "/api/nba/simulations/{espn_event_id}/setup",
    "/api/nba/simulations/{espn_event_id}",
    "/api/nba/simulations/runs/{run_id}/bets",
    "/api/nba/simulations/runs/{run_id}/games/{n}",
)

REQUIRED_NFL_PATHS = (
    "/api/nfl/props/board",
    "/api/nfl/scoreboard/today",
    "/api/nfl/scoreboard",
    "/api/nfl/scoreboard/dates",
    "/api/nfl/games/{espn_event_id}",
    "/api/nfl/games/{espn_event_id}/team-preview",
    "/api/nfl/games/{espn_event_id}/kalshi-prediction",
    "/api/nfl/odds/today",
    "/api/nfl/odds/lines",
    "/api/nfl/players/{player_slug}/profile",
)

REQUIRED_FRONTEND_PATHS = (
    REQUIRED_WNBA_PATHS
    + REQUIRED_MLB_PATHS
    + REQUIRED_NBA_PATHS
    + REQUIRED_NFL_PATHS
)


def export_openapi(path: Path | None = None) -> Path:
    """Write sorted OpenAPI JSON to ``path`` (default: frontend/openapi.json)."""
    out = path or DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    schema = app.openapi()
    text = json.dumps(schema, indent=2, sort_keys=True) + "\n"
    out.write_text(text, encoding="utf-8")
    return out
