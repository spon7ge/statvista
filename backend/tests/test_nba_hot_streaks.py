"""Hot-streak picks from made-up nightly log rows."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.domains.nba import game_detail as svc
from app.domains.nba.hot_streaks import pick_hot_streaks
from app.domains.nba.schemas_game_detail import (
    GameDetailInjuries,
    GameDetailInjury,
    GameDetailTeam,
    NbaGameDetail,
)
from app.domains.nba.schemas_scoreboard import NbaScoreboardResponse

FIXTURES = Path(__file__).parent / "fixtures"
TIP = date(2026, 12, 23)


def _game_day(index: int) -> str:
    return (date(2026, 11, 1) + timedelta(days=index)).isoformat()


def _row(
    name: str,
    team: str,
    index: int,
    *,
    game_id: str | None = None,
    season_type: str = "Regular Season",
    minutes: float = 32.0,
    pts: float = 18.0,
    reb: float = 4.0,
    ast: float = 3.0,
    fg3m: float = 1.0,
    blk: float = 0.3,
    stl: float = 0.8,
    game_date: str | None = None,
) -> dict:
    return {
        "PLAYER_NAME": name,
        "TEAM_ABBREVIATION": team,
        "GAME_DATE": f"{game_date or _game_day(index)}T00:00:00",
        "GAME_ID": game_id or f"{team}-{index}",
        "SEASON_TYPE": season_type,
        "MIN": minutes,
        "PTS": pts,
        "REB": reb,
        "AST": ast,
        "FG3M": fg3m,
        "BLK": blk,
        "STL": stl,
    }


def _season(
    name: str,
    team: str,
    *,
    games: int = 20,
    minutes: float = 32.0,
    base: dict | None = None,
    last5: dict | None = None,
    start: int = 0,
) -> list[dict]:
    quiet = {
        "pts": 18.0,
        "reb": 4.0,
        "ast": 3.0,
        "fg3m": 1.0,
        "blk": 0.3,
        "stl": 0.8,
    }
    quiet.update(base or {})
    hot = dict(quiet)
    hot.update(last5 or {})
    rows = []
    for offset in range(games):
        stats = hot if offset >= games - 5 else quiet
        # Small wobble so the season standard deviation is not zero.
        wobble = 0.2 if offset % 2 == 0 else -0.2
        rows.append(
            _row(
                name,
                team,
                start + offset,
                minutes=minutes,
                pts=stats["pts"] + wobble,
                reb=stats["reb"],
                ast=stats["ast"],
                fg3m=stats["fg3m"],
                blk=stats["blk"],
                stl=stats["stl"],
            )
        )
    return rows


def _team_games(team: str, count: int = 6, start: int = 0) -> list[dict]:
    return [
        {
            "TEAM_ABBREVIATION": team,
            "GAME_DATE": f"{_game_day(start + index)}T00:00:00",
            "GAME_ID": f"{team}-{start + index}",
            "SEASON_TYPE": "Regular Season",
            "MIN": 240,
        }
        for index in range(count)
    ]


def _pick(player_rows, team_rows=None, **kwargs):
    return pick_hot_streaks(
        player_rows,
        team_rows if team_rows is not None else [],
        away_abbrev=kwargs.get("away_abbrev", "LAL"),
        home_abbrev=kwargs.get("home_abbrev", "PHX"),
        tip_date=kwargs.get("tip_date", TIP),
        roster_teams=kwargs.get("roster_teams"),
        injuries=kwargs.get("injuries"),
    )


def test_picks_top_three_across_both_teams_including_one_team_sweep():
    rows = []
    rows += _season("Alpha Scorer", "LAL", last5={"pts": 36})
    rows += _season("Beta Scorer", "LAL", last5={"pts": 34})
    rows += _season("Gamma Scorer", "LAL", last5={"pts": 32})
    rows += _season("Delta Scorer", "PHX", last5={"pts": 28})
    picked = _pick(rows)
    assert [row["name"] for row in picked] == [
        "Alpha Scorer",
        "Beta Scorer",
        "Gamma Scorer",
    ]
    assert {row["side"] for row in picked} == {"away"}


def test_player_hot_in_two_stats_appears_once_with_higher_score():
    rows = _season("Two Stat", "LAL", last5={"pts": 40, "ast": 12})
    picked = _pick(rows)
    assert len(picked) == 1
    assert picked[0]["name"] == "Two Stat"
    assert picked[0]["stat"] in {"pts", "ast"}
    only_pts = _pick(_season("Two Stat", "LAL", last5={"pts": 40}))
    only_ast = _pick(_season("Two Stat", "LAL", last5={"ast": 12}))
    assert only_pts and only_ast
    winner = "pts" if only_pts[0]["score"] >= only_ast[0]["score"] else "ast"
    assert picked[0]["stat"] == winner


@pytest.mark.parametrize(
    "rows, kwargs",
    [
        (_season("Short Season", "LAL", games=14, last5={"pts": 36}), {}),
        (_season("Low Minutes", "LAL", minutes=18, last5={"pts": 36}), {}),
        (_season("Below Floor", "LAL", base={"pts": 6.0}, last5={"pts": 11.5}), {}),
        (
            _season("Two Hot Games", "LAL", last5={"pts": 22})[:-5]
            + [
                _row("Two Hot Games", "LAL", 15, pts=30),
                _row("Two Hot Games", "LAL", 16, pts=30),
                _row("Two Hot Games", "LAL", 17, pts=18),
                _row("Two Hot Games", "LAL", 18, pts=18),
                _row("Two Hot Games", "LAL", 19, pts=18),
            ],
            {},
        ),
    ],
)
def test_player_filters_drop_unqualified_rows(rows, kwargs):
    assert _pick(rows, **kwargs) == []


def test_inactive_player_is_left_out():
    rows = _season("Benchwarmer", "LAL", last5={"pts": 36})
    # Team games share ids with the player season, then three newer games he missed.
    team_rows = _team_games("LAL", count=20, start=0) + _team_games("LAL", count=3, start=40)
    assert _pick(rows, team_rows) == []


def test_out_player_is_left_out_and_day_to_day_stays():
    rows = _season("Hurt Star", "LAL", last5={"pts": 36})
    out = _pick(
        rows,
        injuries=[("Hurt Star", "Out")],
    )
    assert out == []
    suspended = _pick(rows, injuries=[("Hurt Star", "suspension")])
    assert suspended == []
    day = _pick(rows, injuries=[("Hurt Star", "Day-To-Day")])
    assert [row["name"] for row in day] == ["Hurt Star"]


def test_small_blocks_bump_is_not_hot():
    rows = _season("Rim Helper", "LAL", base={"blk": 0.3}, last5={"blk": 1.0})
    assert _pick(rows) == []


def test_preseason_duplicate_ids_and_tip_date_games_are_ignored():
    rows = _season("Clean Sample", "LAL", last5={"pts": 20})
    rows.append(
        _row(
            "Clean Sample",
            "LAL",
            0,
            game_id="pre-1",
            season_type="Pre Season",
            pts=50,
        )
    )
    rows.append(dict(rows[-2]))
    rows.append(
        _row(
            "Clean Sample",
            "LAL",
            40,
            game_id="tip-day",
            pts=50,
            game_date=TIP.isoformat(),
        )
    )
    rows.append(
        _row(
            "Clean Sample",
            "LAL",
            41,
            game_id="after-tip",
            pts=50,
            game_date=(TIP + timedelta(days=1)).isoformat(),
        )
    )
    assert _pick(rows) == []


def test_gs_matches_gsw_and_traded_player_uses_roster_team():
    warriors = _season("Splash", "GSW", last5={"pts": 36})
    picked = _pick(warriors, away_abbrev="GS", home_abbrev="PHX")
    assert picked and picked[0]["side"] == "away"

    traded = _season("Moved Star", "PHX", last5={"pts": 36})
    picked = _pick(
        traded,
        roster_teams={"moved star": "LAL"},
        away_abbrev="LAL",
        home_abbrev="PHX",
    )
    assert picked and picked[0]["side"] == "away"


def test_two_qualifiers_return_two():
    rows = _season("One", "LAL", last5={"pts": 36})
    rows += _season("Two", "PHX", last5={"pts": 34})
    picked = _pick(rows)
    assert len(picked) == 2


def _detail(status: str = "scheduled") -> NbaGameDetail:
    return NbaGameDetail(
        espn_event_id="401810001",
        status=status,  # type: ignore[arg-type]
        status_label="7:00 PM ET" if status == "scheduled" else status,
        venue="Footprint Center",
        game_date="2026-12-23",
        away=GameDetailTeam(
            id="13", abbrev="LAL", name="Los Angeles Lakers", score=None, color="#552583"
        ),
        home=GameDetailTeam(
            id="21", abbrev="PHX", name="Phoenix Suns", score=None, color="#1D1160"
        ),
        fg_made=0,
        fg_attempted=0,
        latest_play=None,
        shots=[],
        plays=[],
        win_probability=None,
        matchup_prediction=None,
        projected_starters=None,
        season_leaders=None,
        injuries=None,
        box_score=None,
        fetched_at="2026-12-23T00:00:00Z",
    )


@pytest.mark.asyncio
async def test_attach_formats_strings_and_leaves_null_when_nobody_qualifies(monkeypatch):
    rows = _season("Quiet Night", "LAL", last5={"pts": 18})
    monkeypatch.setattr(
        svc,
        "read_cached_logs",
        lambda league: {"player_base": rows, "team_base": []},
    )
    monkeypatch.setattr(
        svc,
        "season_logs_status",
        lambda league: {"fetched_at": 1.0, "age_hours": 1, "rows": {}},
    )
    monkeypatch.setattr(svc, "get_nba_player_index", AsyncMock(return_value={}))
    attached = await svc._attach_hot_streaks(_detail())
    assert attached.hot_streaks is None

    hot_rows = _season("Devin Booker", "PHX", last5={"pts": 36.4})
    # Rebuild so the last-five points average is exactly 36.4 after the wobble.
    hot_rows = _season("Hot Home", "PHX", last5={"pts": 36})
    monkeypatch.setattr(
        svc,
        "read_cached_logs",
        lambda league: {"player_base": hot_rows, "team_base": []},
    )
    attached = await svc._attach_hot_streaks(_detail())
    assert attached.hot_streaks is not None
    player = attached.hot_streaks.players[0]
    assert player.team_abbrev == "PHX"
    assert player.last5_avg == f"{float(player.last5_avg):.1f}"
    assert player.diff == f"{float(player.last5_avg) - float(player.season_avg):.1f}"
    assert len(player.games) == 5
    last5_pts = [row["PTS"] for row in hot_rows[-5:]]
    assert player.games == last5_pts


def _scheduled_payload() -> dict:
    return json.loads((FIXTURES / "espn_nba_summary.json").read_text())


def _live_payload() -> dict:
    payload = _scheduled_payload()
    payload["header"]["competitions"][0]["status"] = {
        "type": {
            "name": "STATUS_IN_PROGRESS",
            "state": "in",
            "shortDetail": "2:51 - 4th",
        }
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

    async def fake_scoreboard(date_et: str) -> NbaScoreboardResponse:
        return NbaScoreboardResponse(
            date=date_et,
            fetched_at="2026-10-20T19:30:00-04:00",
            games=[],
        )

    monkeypatch.setattr(svc, "fetch_espn_summary", fake_fetch)
    monkeypatch.setattr(svc, "get_scoreboard_for_date", fake_scoreboard)
    monkeypatch.setattr(svc, "read_cached_logs", lambda league: {"team_base": [], "player_base": []})
    monkeypatch.setattr(
        svc, "_projected_starters_from_rotowire", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        svc, "_fetch_prior_game_summaries", AsyncMock(return_value={})
    )
    monkeypatch.setattr(
        svc, "attach_espn_scoreboard_records", AsyncMock(side_effect=lambda detail, payload: detail)
    )
    monkeypatch.setattr(svc, "pick_hot_streaks", picker)
    return await svc.get_game_detail("401810001")


@pytest.mark.asyncio
async def test_picker_error_still_returns_game_detail(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("logs unreadable")

    detail = await _refresh_with(monkeypatch, _scheduled_payload(), boom)
    assert detail.espn_event_id == "401810001"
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


@pytest.mark.asyncio
async def test_listed_out_uses_detail_injuries(monkeypatch):
    rows = _season("Hurt Star", "NYK", last5={"pts": 36})
    detail = _detail()
    detail = detail.model_copy(
        update={
            "away": GameDetailTeam(
                id="18",
                abbrev="NYK",
                name="New York Knicks",
                score=None,
                color="#006BB6",
            ),
            "home": GameDetailTeam(
                id="2",
                abbrev="BOS",
                name="Boston Celtics",
                score=None,
                color="#007A33",
            ),
            "injuries": GameDetailInjuries(
                away=[
                    GameDetailInjury(
                        name="Hurt Star",
                        position="G",
                        status="Out",
                        detail=None,
                    )
                ],
                home=[],
            ),
        }
    )
    monkeypatch.setattr(
        svc,
        "read_cached_logs",
        lambda league: {"player_base": rows, "team_base": []},
    )
    monkeypatch.setattr(
        svc,
        "season_logs_status",
        lambda league: {"fetched_at": 1.0, "age_hours": 1, "rows": {}},
    )
    monkeypatch.setattr(svc, "get_nba_player_index", AsyncMock(return_value={}))
    attached = await svc._attach_hot_streaks(detail)
    assert attached.hot_streaks is None
