"""NFL hot-streak picks from made-up weekly log rows."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.domains.nfl import game_detail as svc
from app.domains.nfl.hot_streaks import pick_hot_streaks
from app.domains.nfl.schemas_game_detail import (
    NflGameDetail,
    NflGameDetailInjuries,
    NflGameDetailInjury,
    NflGameDetailTeam,
)

FIXTURES = Path(__file__).parent / "fixtures"
TIP = date(2026, 12, 24)


def _day(week: int) -> str:
    return (date(2026, 9, 10) + timedelta(days=7 * (week - 1))).isoformat()


def _row(
    name: str,
    team: str,
    week: int,
    *,
    player_id: str | None = None,
    position: str = "WR",
    pass_yds: float = 0,
    rush_yds: float = 0,
    rec_yds: float = 0,
    targets: float = 0,
    carries: float = 0,
    attempts: float = 0,
    solo: float = 0,
    assists: float = 0,
    sacks: float = 0,
    ints: float = 0,
) -> dict:
    return {
        "player_id": player_id or name,
        "player_display_name": name,
        "position": position,
        "team": team,
        "week": week,
        "season": 2026,
        "season_type": "REG",
        "game_id": f"2026_{week}_{team}",
        "attempts": attempts,
        "passing_yards": pass_yds,
        "carries": carries,
        "rushing_yards": rush_yds,
        "targets": targets,
        "receptions": 1 if rec_yds else 0,
        "receiving_yards": rec_yds,
        "def_tackles_solo": solo,
        "def_tackle_assists": assists,
        "def_sacks": sacks,
        "def_interceptions": ints,
        "def_pass_defended": 0,
        "fg_att": 0,
        "pat_att": 0,
        "punt_attempts": 0,
        "pt_att": 0,
        "punt_returns": 0,
        "kickoff_returns": 0,
    }


def _schedule(team: str, weeks: int = 8) -> list[dict]:
    rows = []
    for week in range(1, weeks + 1):
        rows.append(
            {
                "game_id": f"2026_{week}_{team}",
                "gameday": _day(week),
                "game_type": "REG",
                "week": week,
                "away_team": team,
                "home_team": "NYG",
            }
        )
    return rows


def _season(
    name: str,
    team: str,
    *,
    games: int = 8,
    position: str = "WR",
    base: dict | None = None,
    last3: dict | None = None,
) -> list[dict]:
    quiet = {
        "pass_yds": 0,
        "rush_yds": 0,
        "rec_yds": 40,
        "targets": 6,
        "carries": 0,
        "attempts": 0,
        "solo": 0,
        "assists": 0,
        "sacks": 0,
        "ints": 0,
    }
    quiet.update(base or {})
    hot = dict(quiet)
    hot.update(last3 or {})
    rows = []
    for week in range(1, games + 1):
        stats = hot if week > games - 3 else quiet
        wobble = 2 if week % 2 == 0 else -2
        rows.append(
            _row(
                name,
                team,
                week,
                position=position,
                pass_yds=stats["pass_yds"],
                rush_yds=stats["rush_yds"],
                rec_yds=stats["rec_yds"] + (wobble if stats["rec_yds"] else 0),
                targets=stats["targets"],
                carries=stats["carries"],
                attempts=stats["attempts"],
                solo=stats["solo"] + (0.2 if week % 2 == 0 else -0.2),
                assists=stats["assists"],
                sacks=stats["sacks"],
                ints=stats["ints"],
            )
        )
    return rows


def _pick(player_rows, **kwargs):
    teams = {str(row.get("team")) for row in player_rows}
    schedules = []
    for team in teams:
        schedules.extend(_schedule(team, weeks=max(int(row["week"]) for row in player_rows)))
    return pick_hot_streaks(
        player_rows,
        kwargs.get("schedules", schedules),
        away_abbrev=kwargs.get("away_abbrev", "HOU"),
        home_abbrev=kwargs.get("home_abbrev", "PHI"),
        tip_date=kwargs.get("tip_date", TIP),
        roster_teams=kwargs.get("roster_teams"),
        injuries=kwargs.get("injuries"),
    )


def test_combines_offense_and_defense_into_top_three():
    rows = []
    rows += _season("Alpha WR", "HOU", last3={"rec_yds": 140})
    rows += _season(
        "Bravo LB",
        "PHI",
        position="LB",
        base={"rec_yds": 0, "targets": 0, "solo": 4, "assists": 3},
        last3={"solo": 9, "assists": 5},
    )
    rows += _season("Charlie WR", "HOU", last3={"rec_yds": 120})
    rows += _season("Delta WR", "PHI", last3={"rec_yds": 90})
    picked = _pick(rows)
    assert len(picked) == 3
    assert {row["name"] for row in picked} <= {
        "Alpha WR",
        "Bravo LB",
        "Charlie WR",
        "Delta WR",
    }
    assert any(row["stat"] in {"tackles", "sacks", "ints"} for row in picked) or any(
        row["name"] == "Bravo LB" for row in picked
    )


def test_uses_last_three_games_not_last_five():
    rows = _season("Hot Finish", "HOU", games=8, last3={"rec_yds": 130})
    # Weeks 4-5 stay quiet; only the last three jump.
    picked = _pick(rows)
    assert picked and picked[0]["name"] == "Hot Finish"
    assert len(picked[0]["games"]) == 3


def test_short_season_and_low_volume_are_dropped():
    assert _pick(_season("Short", "HOU", games=5, last3={"rec_yds": 140})) == []
    quiet = _season("Quiet", "HOU", last3={"rec_yds": 48})
    assert _pick(quiet) == []


def test_was_logs_match_wsh_and_la_logs_match_lar():
    commanders = _season("Hot Commander", "WAS", last3={"rec_yds": 140})
    picked = _pick(commanders, away_abbrev="WSH", home_abbrev="DAL")
    assert picked and picked[0]["side"] == "away"

    rams = _season("Hot Ram", "LA", last3={"rec_yds": 140})
    picked = _pick(rams, away_abbrev="LAR", home_abbrev="SF")
    assert picked and picked[0]["side"] == "away"


def test_out_and_injured_reserve_are_left_out():
    rows = _season("Hurt Star", "HOU", last3={"rec_yds": 140})
    assert _pick(rows, injuries=[("Hurt Star", "Out")]) == []
    assert _pick(rows, injuries=[("Hurt Star", "Injured Reserve")]) == []
    assert [row["name"] for row in _pick(rows, injuries=[("Hurt Star", "Questionable")])] == [
        "Hurt Star"
    ]


def _detail(status: str = "scheduled") -> NflGameDetail:
    return NflGameDetail(
        espn_event_id="401873140",
        status=status,  # type: ignore[arg-type]
        status_label="8:15 PM ET" if status == "scheduled" else status,
        game_date="2026-12-24",
        venue="Lincoln Financial Field",
        away=NflGameDetailTeam(
            id="34", abbrev="HOU", name="Houston Texans", score=None, color="#021018"
        ),
        home=NflGameDetailTeam(
            id="21", abbrev="PHI", name="Philadelphia Eagles", score=None, color="#06424d"
        ),
        scoring_plays=[],
        drives=[],
        team_stats=[],
        fetched_at="2026-12-24T00:00:00Z",
    )


@pytest.mark.asyncio
async def test_attach_formats_strings_and_leaves_null_when_nobody_qualifies(monkeypatch):
    quiet = _season("Quiet Night", "HOU", last3={"rec_yds": 48})
    monkeypatch.setattr(svc, "load_nfl_table", lambda name: _Table(quiet if name == "player_week" else _schedule("HOU")))
    monkeypatch.setattr(svc, "get_nfl_player_index", AsyncMock(return_value={}))
    attached = await svc._attach_hot_streaks(_detail())
    assert attached.hot_streaks is None

    hot = _season("Hot Home", "PHI", last3={"rec_yds": 140})
    monkeypatch.setattr(
        svc,
        "load_nfl_table",
        lambda name: _Table(hot if name == "player_week" else _schedule("PHI")),
    )
    attached = await svc._attach_hot_streaks(_detail())
    assert attached.hot_streaks is not None
    player = attached.hot_streaks.players[0]
    assert player.team_abbrev == "PHI"
    assert player.last3_avg == f"{float(player.last3_avg):.1f}"
    assert player.diff == f"{float(player.last3_avg) - float(player.season_avg):.1f}"
    assert len(player.games) == 3


class _Table:
    def __init__(self, rows: list[dict]):
        self._rows = rows

    def to_dicts(self) -> list[dict]:
        return list(self._rows)


def _scheduled_payload() -> dict:
    return json.loads((FIXTURES / "espn_nfl_summary_scheduled.json").read_text())


def _live_payload() -> dict:
    payload = _scheduled_payload()
    payload["header"]["competitions"][0]["status"] = {
        "type": {"name": "STATUS_IN_PROGRESS", "state": "in", "shortDetail": "Q3 7:40"}
    }
    return payload


def _final_payload() -> dict:
    payload = _scheduled_payload()
    payload["header"]["competitions"][0]["status"] = {
        "type": {
            "name": "STATUS_FINAL",
            "state": "post",
            "completed": True,
            "shortDetail": "Final",
        }
    }
    return payload


async def _refresh_with(monkeypatch, payload: dict, picker):
    svc.clear_game_detail_cache()

    async def fake_fetch(espn_event_id: str) -> dict:
        return payload

    monkeypatch.setattr(svc, "fetch_espn_summary", fake_fetch)
    monkeypatch.setattr(svc, "fetch_espn_depth_chart", AsyncMock(return_value={}))
    monkeypatch.setattr(
        "app.providers.espn.nfl_roster.fetch_espn_roster",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(svc, "pick_hot_streaks", picker)
    return await svc.get_game_detail("401873140")


@pytest.mark.asyncio
async def test_picker_error_still_returns_game_detail(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("logs unreadable")

    detail = await _refresh_with(monkeypatch, _scheduled_payload(), boom)
    assert detail.espn_event_id == "401873140"
    assert detail.hot_streaks is None


@pytest.mark.asyncio
async def test_live_or_final_never_gets_hot_streaks(monkeypatch):
    called = {"n": 0}

    def tracker(*args, **kwargs):
        called["n"] += 1
        return []

    live = await _refresh_with(monkeypatch, _live_payload(), tracker)
    assert live.status == "live"
    assert live.hot_streaks is None
    final = await _refresh_with(monkeypatch, _final_payload(), tracker)
    assert final.status == "final"
    assert final.hot_streaks is None
    assert called["n"] == 0
