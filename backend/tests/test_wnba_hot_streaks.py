"""WNBA hot-streak picks from made-up nightly log rows."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.domains.nba.hot_streaks import pick_hot_streaks
from app.domains.wnba import game_detail as svc
from app.domains.wnba.schemas_game_detail import (
    GameDetailInjuries,
    GameDetailInjury,
    GameDetailTeam,
    WnbaGameDetail,
)

FIXTURES = Path(__file__).parent / "fixtures"
TIP = date(2026, 8, 1)


def _game_day(index: int) -> str:
    return (date(2026, 6, 1) + timedelta(days=index)).isoformat()


def _row(
    name: str,
    team: str,
    index: int,
    *,
    minutes: float = 28.0,
    pts: float = 14.0,
    reb: float = 4.0,
    ast: float = 3.0,
    fg3m: float = 1.0,
    blk: float = 0.3,
    stl: float = 0.8,
) -> dict:
    return {
        "PLAYER_NAME": name,
        "TEAM_ABBREVIATION": team,
        "GAME_DATE": f"{_game_day(index)}T00:00:00",
        "GAME_ID": f"{team}-{index}",
        "SEASON_TYPE": "Regular Season",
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
    last5: dict | None = None,
) -> list[dict]:
    quiet = {"pts": 14.0, "reb": 4.0, "ast": 3.0, "fg3m": 1.0, "blk": 0.3, "stl": 0.8}
    hot = dict(quiet)
    hot.update(last5 or {})
    rows = []
    for offset in range(games):
        stats = hot if offset >= games - 5 else quiet
        wobble = 0.2 if offset % 2 == 0 else -0.2
        rows.append(
            _row(
                name,
                team,
                offset,
                pts=stats["pts"] + wobble,
                reb=stats["reb"],
                ast=stats["ast"],
                fg3m=stats["fg3m"],
                blk=stats["blk"],
                stl=stats["stl"],
            )
        )
    return rows


def _pick(player_rows, **kwargs):
    return pick_hot_streaks(
        player_rows,
        kwargs.get("team_rows", []),
        away_abbrev=kwargs.get("away_abbrev", "LVA"),
        home_abbrev=kwargs.get("home_abbrev", "NYL"),
        tip_date=kwargs.get("tip_date", TIP),
        roster_teams=kwargs.get("roster_teams"),
        injuries=kwargs.get("injuries"),
        league="wnba",
    )


def test_pho_matches_phx_logs_and_gs_matches_gsv():
    mercury = _season("Hot Mercury", "PHX", last5={"pts": 28})
    picked = _pick(mercury, away_abbrev="PHO", home_abbrev="SEA")
    assert picked and picked[0]["side"] == "away"

    valkyries = _season("Splash", "GSV", last5={"pts": 28})
    picked = _pick(valkyries, away_abbrev="GS", home_abbrev="SEA")
    assert picked and picked[0]["side"] == "away"


def test_nba_gs_mapping_does_not_claim_wnba_warriors():
    rows = _season("Splash", "GSW", last5={"pts": 28})
    assert _pick(rows, away_abbrev="GS", home_abbrev="SEA") == []


def _detail(status: str = "scheduled") -> WnbaGameDetail:
    return WnbaGameDetail(
        espn_event_id="401857099",
        status=status,  # type: ignore[arg-type]
        status_label="7:00 PM ET" if status == "scheduled" else status,
        venue="Michelob ULTRA Arena",
        game_date="2026-08-01",
        away=GameDetailTeam(
            id="17", abbrev="LVA", name="Las Vegas Aces", score=None, color="#000000"
        ),
        home=GameDetailTeam(
            id="9", abbrev="NYL", name="New York Liberty", score=None, color="#FFFFFF"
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
        fetched_at="2026-08-01T00:00:00Z",
    )


@pytest.mark.asyncio
async def test_attach_formats_strings_from_the_wnba_cache(monkeypatch):
    rows = _season("Quiet Night", "LVA", last5={"pts": 16})
    seen: dict[str, str] = {}

    def fake_logs(league: str):
        seen["league"] = league
        return {"player_base": rows, "team_base": []}

    monkeypatch.setattr(svc, "read_cached_logs", fake_logs)
    monkeypatch.setattr(
        svc,
        "season_logs_status",
        lambda league: {"fetched_at": 1.0, "age_hours": 1, "rows": {}},
    )
    monkeypatch.setattr(svc, "get_wnba_player_index", AsyncMock(return_value={}))
    attached = await svc._attach_hot_streaks(_detail())
    assert seen["league"] == "wnba"
    assert attached.hot_streaks is None

    hot_rows = _season("Hot Home", "NYL", last5={"pts": 28})
    monkeypatch.setattr(
        svc,
        "read_cached_logs",
        lambda league: {"player_base": hot_rows, "team_base": []},
    )
    attached = await svc._attach_hot_streaks(_detail())
    assert attached.hot_streaks is not None
    player = attached.hot_streaks.players[0]
    assert player.team_abbrev == "NYL"
    assert player.last5_avg == f"{float(player.last5_avg):.1f}"
    assert player.diff == f"{float(player.last5_avg) - float(player.season_avg):.1f}"
    assert len(player.games) == 5


@pytest.mark.asyncio
async def test_listed_out_uses_detail_injuries(monkeypatch):
    rows = _season("Hurt Star", "LVA", last5={"pts": 28})
    detail = _detail().model_copy(
        update={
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
            )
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
    monkeypatch.setattr(svc, "get_wnba_player_index", AsyncMock(return_value={}))
    attached = await svc._attach_hot_streaks(detail)
    assert attached.hot_streaks is None


def _scheduled_payload() -> dict:
    return json.loads((FIXTURES / "espn_wnba_summary_scheduled_preview.json").read_text())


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

    monkeypatch.setattr(svc, "fetch_espn_summary", fake_fetch)
    monkeypatch.setattr(
        svc, "_projected_starters_from_rotowire", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(svc, "_fetch_prior_game_summaries", AsyncMock(return_value={}))
    monkeypatch.setattr(
        svc, "standings_record_last10_map", AsyncMock(return_value={})
    )
    monkeypatch.setattr(svc, "pick_hot_streaks", picker)
    return await svc.get_game_detail("401857099")


@pytest.mark.asyncio
async def test_picker_error_still_returns_game_detail(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("logs unreadable")

    detail = await _refresh_with(monkeypatch, _scheduled_payload(), boom)
    assert detail.espn_event_id == "401857099"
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
