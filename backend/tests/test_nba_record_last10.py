import asyncio
import json
from datetime import date
from pathlib import Path

from app.domains.nba import game_detail as svc
from app.domains.nba.game_detail import records_from_team_logs
from app.domains.nba.schemas_scoreboard import NbaGame, NbaScoreboardResponse, NbaTeam

FIXTURES = Path(__file__).parent / "fixtures"


def test_records_from_team_logs_counts_games_before_tip():
    rows = [
        {
            "TEAM_ABBREVIATION": "OKC",
            "GAME_DATE": "2026-12-01",
            "MIN": 240,
            "WL": "W",
            "MATCHUP": "OKC vs. CHA",
        },
        {
            "TEAM_ABBREVIATION": "OKC",
            "GAME_DATE": "2026-12-03",
            "MIN": 240,
            "WL": "L",
            "MATCHUP": "OKC @ CHA",
        },
        {
            "TEAM_ABBREVIATION": "CHA",
            "GAME_DATE": "2026-12-01",
            "MIN": 240,
            "WL": "L",
            "MATCHUP": "CHA @ OKC",
        },
        {
            "TEAM_ABBREVIATION": "OKC",
            "GAME_DATE": "2026-12-20",
            "MIN": 240,
            "WL": "W",
            "MATCHUP": "OKC vs. BOS",
        },
    ]

    mapping = records_from_team_logs(
        [("away", "OKC"), ("home", "CHA")],
        rows,
        before=date(2026, 12, 18),
    )

    assert mapping["away"] == ("1-1", "1-1")
    assert mapping["home"] == ("0-1", "0-1")


def test_live_game_detail_attaches_records(monkeypatch):
    svc.clear_game_detail_cache()
    payload = json.loads((FIXTURES / "espn_nba_summary.json").read_text())
    competition = payload["header"]["competitions"][0]
    competition["status"] = {
        "type": {
            "name": "STATUS_IN_PROGRESS",
            "state": "in",
            "shortDetail": "2:51 - 4th",
        }
    }

    async def fake_fetch(event_id: str) -> dict:
        assert event_id == "401810001"
        return payload

    async def fake_scoreboard(date_et: str) -> NbaScoreboardResponse:
        assert date_et == "2026-10-20"
        return NbaScoreboardResponse(
            date=date_et,
            fetched_at="2026-10-20T19:30:00-04:00",
            games=[
                NbaGame(
                    id="espn-401810001",
                    espn_event_id="401810001",
                    status="live",
                    status_label="2:51 - 4th",
                    start_time_et="2026-10-20T19:30:00-04:00",
                    away=NbaTeam(
                        abbrev="NYK",
                        name="New York Knicks",
                        score=101,
                        record="11-16",
                    ),
                    home=NbaTeam(
                        abbrev="BOS",
                        name="Boston Celtics",
                        score=95,
                        record="5-21",
                    ),
                )
            ],
        )

    monkeypatch.setattr(svc, "fetch_espn_summary", fake_fetch)
    monkeypatch.setattr(svc, "get_scoreboard_for_date", fake_scoreboard)
    monkeypatch.setattr(
        svc,
        "read_cached_logs",
        lambda league: {
            "team_base": [
                {
                    "TEAM_ABBREVIATION": "NYK",
                    "GAME_DATE": "2026-10-18",
                    "MIN": 240,
                    "WL": "W",
                    "MATCHUP": "NYK vs. BOS",
                },
                {
                    "TEAM_ABBREVIATION": "BOS",
                    "GAME_DATE": "2026-10-18",
                    "MIN": 240,
                    "WL": "L",
                    "MATCHUP": "BOS @ NYK",
                },
            ]
        },
    )

    detail = asyncio.run(svc.get_game_detail("401810001"))
    assert detail.status == "live"
    assert detail.away.record == "11-16"
    assert detail.home.record == "5-21"
