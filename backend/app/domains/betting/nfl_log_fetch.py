"""nflverse downloads for the weekly NFL cache.

Each seasonal table is one season. Schedules, draft, combine, and officials
default to every year back to 1999, so the caller always passes the season.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class NflDataset:
    name: str
    loader: str
    seasonal: bool = True
    kwargs: tuple[tuple[str, Any], ...] = ()


def _spec(
    name: str,
    loader: str,
    seasonal: bool = True,
    **kwargs: Any,
) -> NflDataset:
    return NflDataset(name, loader, seasonal, tuple(kwargs.items()))


# One row per player per game is player_week. The other summary levels and
# the remaining nflverse tables are the rest of the public dump for that season.
DATASETS: tuple[NflDataset, ...] = (
    _spec("pbp", "load_pbp"),
    _spec("player_week", "load_player_stats", summary_level="week"),
    _spec("player_reg", "load_player_stats", summary_level="reg"),
    _spec("player_post", "load_player_stats", summary_level="post"),
    _spec("team_week", "load_team_stats", summary_level="week"),
    _spec("team_reg", "load_team_stats", summary_level="reg"),
    _spec("team_post", "load_team_stats", summary_level="post"),
    _spec("rosters", "load_rosters"),
    _spec("rosters_weekly", "load_rosters_weekly"),
    _spec("schedules", "load_schedules"),
    _spec("injuries", "load_injuries"),
    _spec("snap_counts", "load_snap_counts"),
    _spec("depth_charts", "load_depth_charts"),
    _spec("nextgen_passing", "load_nextgen_stats", stat_type="passing"),
    _spec("nextgen_receiving", "load_nextgen_stats", stat_type="receiving"),
    _spec("nextgen_rushing", "load_nextgen_stats", stat_type="rushing"),
    _spec("officials", "load_officials"),
    _spec("participation", "load_participation"),
    _spec("pfr_pass_week", "load_pfr_advstats", stat_type="pass", summary_level="week"),
    _spec("pfr_pass_season", "load_pfr_advstats", stat_type="pass", summary_level="season"),
    _spec("pfr_rush_week", "load_pfr_advstats", stat_type="rush", summary_level="week"),
    _spec("pfr_rush_season", "load_pfr_advstats", stat_type="rush", summary_level="season"),
    _spec("pfr_rec_week", "load_pfr_advstats", stat_type="rec", summary_level="week"),
    _spec("pfr_rec_season", "load_pfr_advstats", stat_type="rec", summary_level="season"),
    _spec("pfr_def_week", "load_pfr_advstats", stat_type="def", summary_level="week"),
    _spec("pfr_def_season", "load_pfr_advstats", stat_type="def", summary_level="season"),
    _spec("ftn_charting", "load_ftn_charting"),
    _spec("draft_picks", "load_draft_picks"),
    _spec("combine", "load_combine"),
    _spec("ff_opportunity_weekly", "load_ff_opportunity", stat_type="weekly"),
    _spec("ff_opportunity_pbp_pass", "load_ff_opportunity", stat_type="pbp_pass"),
    _spec("ff_opportunity_pbp_rush", "load_ff_opportunity", stat_type="pbp_rush"),
    _spec("teams", "load_teams", seasonal=False),
    _spec("players", "load_players", seasonal=False),
    _spec("contracts", "load_contracts", seasonal=False),
    _spec("trades", "load_trades", seasonal=False),
    _spec("ff_playerids", "load_ff_playerids", seasonal=False),
    _spec("ff_rankings", "load_ff_rankings", seasonal=False, type="all"),
)


def current_nfl_season() -> int:
    """Fall season year from nflverse. 2026 means the 2026-27 season."""
    import nflreadpy as nfl

    return int(nfl.get_current_season())


def fetch_dataset(spec: NflDataset, season: int | None):
    """Download one table. Seasonal loaders always receive ``season``."""
    import nflreadpy as nfl

    loader = getattr(nfl, spec.loader)
    kwargs = dict(spec.kwargs)
    if spec.seasonal:
        if season is None:
            raise ValueError(f"{spec.name} requires a season")
        kwargs["seasons"] = season
    frame = loader(**kwargs)
    if not hasattr(frame, "height") or not hasattr(frame, "write_parquet"):
        raise TypeError(f"{spec.loader} did not return a polars frame")
    return frame
