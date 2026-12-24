"""NBA player profile: season from logs, career and bio from ESPN fixtures."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi import HTTPException, Response

from app.domains.betting import season_log_cache as cache
from app.domains.betting.season_log_index import clear_player_index_cache
from app.domains.nba.player_profile import get_player_profile
from app.domains.nba.routes import nba_player_profile
from app.domains.nba.schemas_scoreboard import NbaGame, NbaScoreboardResponse, NbaTeam

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _empty_scoreboard(monkeypatch):
    async def empty_today():
        return NbaScoreboardResponse(date="2026-12-23", games=[], fetched_at="2026-12-23T00:00:00")

    async def empty_date(date_et: str):
        return NbaScoreboardResponse(date=date_et, games=[], fetched_at="2026-12-23T00:00:00")

    monkeypatch.setattr(
        "app.domains.nba.player_profile.get_today_scoreboard",
        empty_today,
        raising=False,
    )
    monkeypatch.setattr(
        "app.domains.nba.player_profile.get_scoreboard_for_date",
        empty_date,
        raising=False,
    )


def _player_row(**overrides):
    row = {
        "PLAYER_NAME": "Cooper Flagg",
        "TEAM_ABBREVIATION": "DAL",
        "TEAM_ID": "1610612742",
        "GAME_DATE": "2026-12-22T00:00:00",
        "GAME_ID": "0022600422",
        "MATCHUP": "DAL @ GSW",
        "WL": "W",
        "SEASON_TYPE": "Regular Season",
        "MIN": 37.19,
        "PTS": 29,
        "REB": 8,
        "OREB": 3,
        "DREB": 5,
        "AST": 7,
        "STL": 1,
        "BLK": 2,
        "TOV": 4,
        "PF": 2,
        "FGM": 9,
        "FGA": 17,
        "FG3M": 3,
        "FG3A": 7,
        "FTM": 8,
        "FTA": 9,
        "PLUS_MINUS": 9,
    }
    row.update(overrides)
    return row


def _team_row(**overrides):
    row = {
        "TEAM_ABBREVIATION": "DAL",
        "TEAM_ID": "1610612742",
        "GAME_ID": "0022600422",
        "GAME_DATE": "2026-12-22T00:00:00",
        "MATCHUP": "DAL @ GSW",
        "WL": "W",
        "SEASON_TYPE": "Regular Season",
        "PTS": 128,
        "PLUS_MINUS": 10,
    }
    row.update(overrides)
    return row


def _write_logs(directory, player_rows, team_rows) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": cache.CACHE_VERSION,
        "fetched_at": time.time(),
        "logs": {"player_base": player_rows, "team_base": team_rows},
    }
    (directory / "nba.json").write_text(json.dumps(payload))


def _index_for(name: str, espn_id: str, team: str = "DAL"):
    from app.providers.espn.nba_roster import norm_player_name

    return {
        norm_player_name(name): {
            "espn_id": espn_id,
            "position": "F",
            "team_abbrev": team,
            "headshot_url": f"https://a.espncdn.com/i/headshots/nba/players/full/{espn_id}.png",
        }
    }


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    clear_player_index_cache()
    _write_logs(
        tmp_path,
        [
            _player_row(),
            _player_row(
                GAME_DATE="2026-12-19T00:00:00",
                GAME_ID="0022600398",
                MATCHUP="DAL vs. CHI",
                WL="W",
                MIN=33.4,
                PTS=48,
                REB=7,
                OREB=0,
                DREB=7,
                AST=8,
                STL=1,
                BLK=1,
                TOV=2,
                PF=1,
                FGM=16,
                FGA=24,
                FG3M=4,
                FG3A=8,
                FTM=12,
                FTA=13,
                PLUS_MINUS=12,
            ),
            _player_row(
                GAME_DATE="2026-10-10T00:00:00",
                GAME_ID="pre",
                MATCHUP="DAL vs. LAL",
                SEASON_TYPE="Pre Season",
                PTS=99,
                FGM=40,
                FGA=40,
            ),
            _player_row(
                GAME_DATE="2026-05-01T00:00:00",
                GAME_ID="playoff",
                MATCHUP="DAL vs. LAL",
                SEASON_TYPE="Playoffs",
                PTS=40,
                FGM=15,
                FGA=20,
            ),
        ],
        [
            _team_row(),
            _team_row(
                GAME_ID="0022600398",
                MATCHUP="DAL vs. CHI",
                PTS=140,
                PLUS_MINUS=20,
            ),
        ],
    )


def _load(name: str):
    return json.loads((FIXTURES / name).read_text())


async def _espn_ok(monkeypatch, slug="cooper-flagg", espn_id="5041939", team="DAL"):
    async def fake_index():
        return _index_for("Cooper Flagg" if slug == "cooper-flagg" else "Luka Doncic", espn_id, team)

    async def fake_json(key, url, **kwargs):
        if url.endswith("/stats"):
            return _load(f"espn_nba_athlete_{slug}_stats.json")
        if "/athletes/" in url:
            return _load(f"espn_nba_athlete_{slug}.json")
        if url.endswith("/roster"):
            roster_path = FIXTURES / f"espn_nba_roster_{slug}.json"
            athlete = json.loads(roster_path.read_text()) if roster_path.exists() else {}
            return {"athletes": [athlete] if athlete else []}
        raise AssertionError(url)

    monkeypatch.setattr("app.domains.nba.player_slug.get_nba_player_index", fake_index)
    monkeypatch.setattr("app.domains.nba.player_profile.get_json", fake_json)
    monkeypatch.setattr("app.providers.espn.nba_roster.get_json", fake_json)

    async def empty_today():
        return NbaScoreboardResponse(date="2026-12-23", games=[], fetched_at="2026-12-23T00:00:00")

    async def empty_date(date_et: str):
        return NbaScoreboardResponse(date=date_et, games=[], fetched_at="2026-12-23T00:00:00")

    monkeypatch.setattr("app.domains.nba.player_profile.get_today_scoreboard", empty_today)
    monkeypatch.setattr("app.domains.nba.player_profile.get_scoreboard_for_date", empty_date)


@pytest.mark.asyncio
async def test_season_averages_ignore_preseason_and_playoffs(monkeypatch):
    await _espn_ok(monkeypatch)
    profile = await get_player_profile("cooper-flagg")
    assert profile.season is not None
    assert profile.season.label == "2026-27"
    assert profile.season.gp == 2
    assert profile.season.ppg == 38.5
    assert profile.games[0].date == "2026-12-22"
    assert all(game.date != "2026-10-10" for game in profile.games)


@pytest.mark.asyncio
async def test_splits_use_regular_season_logs(monkeypatch):
    await _espn_ok(monkeypatch)
    profile = await get_player_profile("cooper-flagg")
    groups = {group.title: group for group in profile.splits}
    assert [group.title for group in profile.splits] == [
        "Overall",
        "Location",
        "Result",
        "Days Rest",
        "Month",
        "Conference",
        "Division",
        "Opponent",
    ]
    overall = groups["Overall"].rows[0]
    assert overall.label == "2026-27"
    assert overall.gp == 2
    assert overall.ppg == 38.5
    assert overall.fg_pct == 61.0
    assert overall.ts_pct == 76.0
    assert overall.dreb == 6.0
    location = {row.label: row for row in groups["Location"].rows}
    assert location["Home"].gp == 1
    assert location["Home"].ppg == 48.0
    assert location["Road"].gp == 1
    assert location["Road"].ppg == 29.0
    assert [row.label for row in groups["Result"].rows] == ["Wins"]
    rest = {row.label: row.gp for row in groups["Days Rest"].rows}
    assert rest == {"2": 1, "3+": 1}
    assert [row.label for row in groups["Month"].rows] == ["December"]
    conference = {row.label: row.gp for row in groups["Conference"].rows}
    assert conference == {"Eastern": 1, "Western": 1}
    division = {row.label: row.gp for row in groups["Division"].rows}
    assert division == {"Central": 1, "Pacific": 1}
    opponent = {row.label: row.ppg for row in groups["Opponent"].rows}
    assert opponent == {"CHI": 48.0, "GSW": 29.0}


@pytest.mark.asyncio
async def test_percentages_come_from_totals_not_game_averages(monkeypatch):
    await _espn_ok(monkeypatch)
    profile = await get_player_profile("cooper-flagg")
    # 9/17 + 16/24 = 25/41 = 61.0, not the mean of 52.9 and 66.7
    assert profile.season is not None
    assert profile.season.fg_pct == 61.0
    assert profile.season.fg3_pct == 46.7
    assert profile.season.ft_pct == 90.9
    # TS% = PTS / (2 * (FGA + 0.44 * FTA)) = 77 / (2 * (41 + 0.44 * 22))
    assert profile.season.ts_pct == 76.0


@pytest.mark.asyncio
async def test_score_join_for_a_win_and_a_loss(monkeypatch, tmp_path):
    await _espn_ok(monkeypatch)
    win = await get_player_profile("cooper-flagg")
    assert win.games[0].wl == "W"
    assert win.games[0].team_score == 128
    assert win.games[0].opp_score == 118
    assert win.games[0].opp == "GSW"
    assert win.games[0].home_away == "away"

    _write_logs(
        tmp_path,
        [
            _player_row(
                GAME_DATE="2026-12-17T00:00:00",
                GAME_ID="0022600382",
                MATCHUP="DAL @ PHI",
                WL="L",
                PTS=19,
                PLUS_MINUS=-8,
            )
        ],
        [
            _team_row(
                GAME_ID="0022600382",
                MATCHUP="DAL @ PHI",
                WL="L",
                PTS=110,
                PLUS_MINUS=-12,
            )
        ],
    )
    clear_player_index_cache()
    loss = await get_player_profile("cooper-flagg")
    assert loss.games[0].wl == "L"
    assert loss.games[0].team_score == 110
    assert loss.games[0].opp_score == 122


@pytest.mark.asyncio
async def test_espn_down_still_returns_season_and_games(monkeypatch):
    async def fake_index():
        return _index_for("Cooper Flagg", "5041939")

    async def boom(*_args, **_kwargs):
        raise RuntimeError("espn down")

    monkeypatch.setattr("app.domains.nba.player_slug.get_nba_player_index", fake_index)
    monkeypatch.setattr("app.domains.nba.player_profile.get_json", boom)
    profile = await get_player_profile("cooper-flagg")
    assert profile.bio is None
    assert profile.career is None
    assert profile.seasons == []
    assert profile.season is not None
    assert profile.games
    assert profile.splits


@pytest.mark.asyncio
async def test_rostered_player_with_no_games(monkeypatch, tmp_path):
    _write_logs(tmp_path, [], [])
    clear_player_index_cache()

    async def fake_index():
        return _index_for("Dereck Lively II", "4683688", "DAL")

    async def fake_json(key, url, **kwargs):
        if url.endswith("/stats"):
            return {"categories": []}
        return {
            "athlete": {
                "displayName": "Dereck Lively II",
                "jersey": "2",
                "position": {"abbreviation": "C"},
                "displayHeight": "7' 1\"",
                "displayWeight": "230 lbs",
                "displayDOB": "12/2/2004",
                "displayExperience": "4th Season",
                "team": {
                    "abbreviation": "DAL",
                    "name": "Mavericks",
                    "shortDisplayName": "Mavericks",
                },
            }
        }

    monkeypatch.setattr("app.domains.nba.player_slug.get_nba_player_index", fake_index)
    monkeypatch.setattr("app.domains.nba.player_profile.get_json", fake_json)
    profile = await get_player_profile("dereck-lively-ii")
    assert profile.season is None
    assert profile.games == []
    assert profile.splits == []
    assert profile.name == "Dereck Lively II"


@pytest.mark.asyncio
async def test_unknown_player_is_404(monkeypatch):
    async def fake_index():
        return _index_for("Cooper Flagg", "5041939")

    monkeypatch.setattr("app.domains.nba.player_slug.get_nba_player_index", fake_index)
    with pytest.raises(LookupError):
        await get_player_profile("nobody-here")
    with pytest.raises(HTTPException) as exc:
        await nba_player_profile("nobody-here", Response())
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_espn_down_and_unknown_is_502(monkeypatch, tmp_path):
    _write_logs(tmp_path, [], [])
    clear_player_index_cache()

    async def empty_index():
        return {}

    monkeypatch.setattr("app.domains.nba.player_slug.get_nba_player_index", empty_index)
    with pytest.raises(HTTPException) as exc:
        await nba_player_profile("cooper-flagg", Response())
    assert exc.value.status_code == 502


@pytest.mark.asyncio
async def test_career_from_traded_player_fixture(monkeypatch, tmp_path):
    _write_logs(
        tmp_path,
        [
            _player_row(
                PLAYER_NAME="Luka Doncic",
                TEAM_ABBREVIATION="LAL",
                TEAM_ID="1610612747",
            )
        ],
        [],
    )
    clear_player_index_cache()
    await _espn_ok(monkeypatch, slug="luka-doncic", espn_id="3945274", team="LAL")
    profile = await get_player_profile("luka-doncic")
    assert profile.career is not None
    assert profile.career.gp == 538
    assert profile.career.ppg == 29.5
    assert profile.career.rpg == 8.4
    assert profile.career.apg == 8.2
    assert profile.career.fg_pct == 46.8
    # Career totals 15897 PTS, 11395 FGA, 4580 FTA
    assert profile.career.ts_pct == 59.3
    assert profile.team_abbrev == "LAL"
    assert profile.bio is not None
    assert profile.bio.jersey == "77"
    split = next(row for row in profile.seasons if row.label == "2024-25")
    assert split.team_abbrev == "TOT"
    assert split.gp == 50
    assert split.ppg == 28.2
    assert [row.label for row in profile.seasons] == [
        "2026-27",
        "2025-26",
        "2024-25",
        "2023-24",
        "2022-23",
        "2021-22",
        "2020-21",
        "2019-20",
        "2018-19",
    ]


@pytest.mark.asyncio
async def test_flagg_career_matches_fixture_totals(monkeypatch):
    await _espn_ok(monkeypatch)
    profile = await get_player_profile("cooper-flagg")
    assert profile.career is not None
    assert profile.career.gp == 97
    assert profile.career.ppg == 22.6
    assert profile.career.rpg == 6.7
    assert profile.career.apg == 5.4
    assert profile.career.spg == 1.5
    assert profile.career.bpg == 0.9
    assert profile.career.mpg == 33.9
    assert profile.career.fg_pct == 47.4
    assert profile.career.fg3_pct == 29.9
    assert profile.career.ft_pct == 84.8
    assert profile.career.ts_pct == 56.6
    assert profile.bio is not None
    assert profile.bio.birth_date == "2006-12-21"
    assert profile.bio.position == "F"
    assert profile.bio.jersey == "32"
    assert [row.label for row in profile.seasons] == ["2026-27", "2025-26"]
    current, rookie = profile.seasons
    assert current.team_abbrev == "DAL"
    assert current.gp == 27
    assert current.ppg == 26.7
    assert current.rpg == 6.9
    assert current.apg == 7.7
    assert current.ts_pct == 60.8
    assert rookie.team_abbrev == "DAL"
    assert rookie.gp == 70
    assert rookie.ppg == 21.0
    # 2025-26 totals: 1473 PTS, 1194 FGA, 342 FTA
    assert rookie.ts_pct == 54.8


def _scoreboard_game(
    away: str,
    home: str,
    status: str = "scheduled",
) -> NbaGame:
    return NbaGame(
        id=f"{away}-{home}",
        espn_event_id="401910185",
        status=status,  # type: ignore[arg-type]
        status_label=status,
        away=NbaTeam(abbrev=away, name=away),
        home=NbaTeam(abbrev=home, name=home),
        start_time_et="7:00 PM ET",
    )


@pytest.mark.asyncio
async def test_next_game_uses_live_scoreboard_match(monkeypatch):
    await _espn_ok(monkeypatch)

    async def today():
        return NbaScoreboardResponse(
            date="2026-12-23",
            games=[_scoreboard_game("DAL", "SAC", "live")],
            fetched_at="2026-12-23T00:00:00",
        )

    monkeypatch.setattr("app.domains.nba.player_profile.get_today_scoreboard", today)
    profile = await get_player_profile("cooper-flagg")
    assert profile.next_game is not None
    assert profile.next_game.opp == "SAC"
    assert profile.next_game.home_away == "away"
    assert profile.next_game.status == "live"


@pytest.mark.asyncio
async def test_next_game_skips_final_and_matches_gs_to_gsw(monkeypatch):
    await _espn_ok(monkeypatch)
    monkeypatch.setattr(
        "app.domains.nba.player_profile._team",
        lambda *_args, **_kwargs: ("GS", "Warriors"),
    )

    async def today():
        return NbaScoreboardResponse(
            date="2026-12-23",
            games=[_scoreboard_game("GSW", "LAL", "final")],
            fetched_at="2026-12-23T00:00:00",
        )

    async def later(date_et: str):
        games = [_scoreboard_game("PHX", "GSW", "scheduled")] if date_et == "2026-12-26" else []
        return NbaScoreboardResponse(
            date=date_et,
            games=games,
            fetched_at="2026-12-23T00:00:00",
        )

    monkeypatch.setattr("app.domains.nba.player_profile.get_today_scoreboard", today)
    monkeypatch.setattr("app.domains.nba.player_profile.get_scoreboard_for_date", later)
    monkeypatch.setattr("app.domains.nba.player_profile.slate_et_date", lambda: "2026-12-23")
    profile = await get_player_profile("cooper-flagg")
    assert profile.next_game is not None
    assert profile.next_game.opp == "PHX"
    assert profile.next_game.home_away == "home"
    assert profile.next_game.status == "scheduled"


@pytest.mark.asyncio
async def test_profile_cache_header(monkeypatch):
    await _espn_ok(monkeypatch)
    response = Response()
    profile = await nba_player_profile("cooper-flagg", response)
    assert profile.slug == "cooper-flagg"
    assert response.headers["Cache-Control"] == "private, max-age=300"
