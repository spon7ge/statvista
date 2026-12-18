"""stats.nba.com game-log pulls.

The nightly job calls these one at a time. nba_api is imported inside the
call so a process that only reads the cache does not load it.
"""

from __future__ import annotations

import json
import time
from typing import Any

# stats.nba.com often stalls past nba_api's 30s default and then answers.
REQUEST_TIMEOUT_SECONDS = 60
# One attempt plus three retries. The waits are 5s, 15s, and 45s.
RETRY_BACKOFF_SECONDS = (5, 15, 45)
# A full season is about a dozen calls. Space them out so the host is not bursted.
PAUSE_SECONDS = 1.5

SEASON_TYPES = ("Regular Season", "Playoffs", "Pre Season")
# H2H uses regular season and playoffs only. Preseason is not part of last season.
PREV_SEASON_TYPES = ("Regular Season", "Playoffs")
DATASETS = (
    ("player", "Base", "player_base"),
    ("player", "Advanced", "player_adv"),
    ("team", "Base", "team_base"),
    ("team", "Advanced", "team_adv"),
)


def fetch_logs_frame(
    kind: str,
    measure: str,
    season: str,
    season_type: str,
    league_id: str | None,
    timeout: int | None = None,
) -> list[dict[str, Any]]:
    """One season-wide PlayerGameLogs or TeamGameLogs call.

    Headers stay at nba_api's defaults. Passing our own has been enough to
    get a block from stats.nba.com. ``timeout`` is omitted unless the caller
    sets it. The nightly job passes 60s. Pages do not call this.
    """
    kwargs: dict[str, Any] = {
        "season_nullable": season,
        "season_type_nullable": season_type,
        "measure_type_player_game_logs_nullable": measure,
    }
    if timeout is not None:
        kwargs["timeout"] = timeout
    if league_id is not None:
        kwargs["league_id_nullable"] = league_id
    if kind == "player":
        from nba_api.stats.endpoints import playergamelogs

        endpoint = playergamelogs.PlayerGameLogs
    elif kind == "team":
        from nba_api.stats.endpoints import teamgamelogs

        endpoint = teamgamelogs.TeamGameLogs
    else:
        raise ValueError(kind)
    frame = endpoint(**kwargs).get_data_frames()[0]
    return _frame_records(frame)


def fetch_logs_retrying(
    kind: str,
    measure: str,
    season: str,
    season_type: str,
    league_id: str | None,
) -> list[dict[str, Any]]:
    """Retry one call. The last failure propagates so the job can keep the old file."""
    last_error: Exception | None = None
    for attempt in range(len(RETRY_BACKOFF_SECONDS) + 1):
        try:
            return fetch_logs_frame(
                kind,
                measure,
                season,
                season_type,
                league_id,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            last_error = exc
            if attempt == len(RETRY_BACKOFF_SECONDS):
                break
            time.sleep(RETRY_BACKOFF_SECONDS[attempt])
    if last_error is None:
        raise RuntimeError("season log retry ended without a result or an error")
    raise last_error


def _frame_records(frame: Any) -> list[dict[str, Any]]:
    if frame is None or getattr(frame, "empty", True):
        return []
    return json.loads(frame.to_json(orient="records", date_format="iso"))
