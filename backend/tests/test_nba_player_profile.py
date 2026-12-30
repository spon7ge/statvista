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

FIXTURES = Path(__file__).parent / "fixtures"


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


@pytest.mark.asyncio
async def test_profile_exposes_espn_team_colors(monkeypatch):
    await _espn_ok(monkeypatch)
    profile = await get_player_profile("cooper-flagg")
    assert profile.team_color == "#0064B1"
    assert profile.team_alternate_color == "#BBC4CA"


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
    assert [game.date for game in profile.games] == [
        "2026-12-22",
        "2026-12-19",
        "2026-05-01",
    ]


@pytest.mark.asyncio
async def test_l10_averages_use_the_last_ten_regular_season_games(monkeypatch, tmp_path):
    rows = []
    for index in range(12):
        day = 22 - index
        rows.append(
            _player_row(
                GAME_DATE=f"2026-12-{day:02d}T00:00:00",
                GAME_ID=f"g{index}",
                PTS=10 + index,
                FGM=4,
                FGA=10,
                FG3M=1,
                FG3A=4,
                FTM=2,
                FTA=2,
            )
        )
    rows.append(
        _player_row(
            GAME_DATE="2026-05-01T00:00:00",
            GAME_ID="playoff",
            SEASON_TYPE="Playoffs",
            PTS=40,
        )
    )
    _write_logs(tmp_path, rows, [_team_row()])
    clear_player_index_cache()
    await _espn_ok(monkeypatch)
    profile = await get_player_profile("cooper-flagg")
    assert profile.season is not None
    assert profile.season.gp == 12
    assert profile.l10 is not None
    assert profile.l10.gp == 10
    # Newest ten regular games are 10 through 19 points: mean 14.5.
    assert profile.l10.ppg == 14.5
    assert profile.season.ppg == 15.5
    assert len(profile.games) == 13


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
    assert profile.l10 is None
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


@pytest.mark.asyncio
async def test_profile_cache_header(monkeypatch):
    await _espn_ok(monkeypatch)
    response = Response()
    profile = await nba_player_profile("cooper-flagg", response)
    assert profile.slug == "cooper-flagg"
    assert response.headers["Cache-Control"] == "private, max-age=300"




def _nba_advanced_row(**overrides):
    row = {
        "PLAYER_ID": 1642843,
        "PLAYER_NAME": "Cooper Flagg",
        "TEAM_ABBREVIATION": "DAL",
        "TEAM_COUNT": 1,
        "GP": 24,
        "MIN": 32.8,
        "OFF_RATING": 112.7,
        "DEF_RATING": 112.4,
        "NET_RATING": 0.3,
        "AST_PCT": 0.315,
        "AST_TO": 2.69,
        "AST_RATIO": 27.5,
        "OREB_PCT": 0.016,
        "DREB_PCT": 0.177,
        "REB_PCT": 0.101,
        "TM_TOV_PCT": 10.2,
        "EFG_PCT": 0.584,
        "TS_PCT": 0.612,
        "USG_PCT": 0.229,
        "PACE": 99.04,
        "PIE": 0.148,
    }
    row.update(overrides)
    return row


@pytest.mark.asyncio
async def test_seasons_include_official_nba_advanced_stats(monkeypatch, tmp_path):
    await _espn_ok(monkeypatch)
    (tmp_path / "nba_advanced_seasons.json").write_text(json.dumps({
        "seasons": {
            "2026-27": [
                _nba_advanced_row(PLAYER_ID=1, PLAYER_NAME="Other Player", OFF_RATING=90),
                _nba_advanced_row(),
            ],
            "2025-26": [
                _nba_advanced_row(GP=70, OFF_RATING=108.0, NET_RATING=-7.0),
            ],
        }
    }))
    profile = await get_player_profile("cooper-flagg")
    current, previous = profile.seasons
    assert current.advanced.model_dump() == {
        "gp": 24,
        "min": 32.8,
        "off_rtg": 112.7,
        "def_rtg": 112.4,
        "net_rtg": 0.3,
        "ast_pct": 31.5,
        "ast_to": 2.69,
        "ast_ratio": 27.5,
        "oreb_pct": 1.6,
        "dreb_pct": 17.7,
        "reb_pct": 10.1,
        "to_ratio": 10.2,
        "efg_pct": 58.4,
        "ts_pct": 61.2,
        "usg_pct": 22.9,
        "pace": 99.04,
        "pie": 14.8,
    }
    assert previous.advanced.off_rtg == 108.0
    assert previous.advanced.net_rtg == -7.0
    assert current.ppg == 26.7


@pytest.mark.asyncio
async def test_advanced_stats_use_combined_nba_row_for_traded_player(monkeypatch, tmp_path):
    await _espn_ok(monkeypatch, slug="luka-doncic", espn_id="3945274", team="LAL")
    (tmp_path / "nba_advanced_seasons.json").write_text(json.dumps({
        "seasons": {
            "2024-25": [
                _nba_advanced_row(
                    PLAYER_ID=1629029,
                    PLAYER_NAME="Luka Dončić",
                    TEAM_ABBREVIATION="LAL",
                    TEAM_COUNT=2,
                    GP=50,
                    OFF_RATING=119.6,
                )
            ]
        }
    }))
    profile = await get_player_profile("luka-doncic")
    split = next(row for row in profile.seasons if row.label == "2024-25")
    assert split.team_abbrev == "TOT"
    assert split.advanced.gp == 50
    assert split.advanced.off_rtg == 119.6


@pytest.mark.asyncio
async def test_advanced_stats_fall_back_to_cached_regular_season(monkeypatch, tmp_path):
    await _espn_ok(monkeypatch)
    path = tmp_path / "nba.json"
    payload = json.loads(path.read_text())
    payload["logs"]["player_adv"] = [
        {
            "PLAYER_NAME": "Cooper Flagg", "SEASON_YEAR": "2026-27",
            "SEASON_TYPE": "Regular Season", "TEAM_ABBREVIATION": "DAL",
            "MIN": 30, "POSS": 60, "OFF_RATING": 110, "DEF_RATING": 105,
            "NET_RATING": 5, "USG_PCT": 0.25, "TM_TOV_PCT": 10,
            "PACE": 99, "PIE": 0.12,
        },
        {
            "PLAYER_NAME": "Cooper Flagg", "SEASON_YEAR": "2026-27",
            "SEASON_TYPE": "Regular Season", "TEAM_ABBREVIATION": "DAL",
            "MIN": 40, "POSS": 60, "OFF_RATING": 120, "DEF_RATING": 105,
            "NET_RATING": 15, "USG_PCT": 0.35, "TM_TOV_PCT": 12,
            "PACE": 101, "PIE": 0.16,
        },
        {
            "PLAYER_NAME": "Cooper Flagg", "SEASON_YEAR": "2026-27",
            "SEASON_TYPE": "Playoffs", "TEAM_ABBREVIATION": "DAL",
            "MIN": 48, "POSS": 90, "OFF_RATING": 200, "USG_PCT": 0.9,
        },
    ]
    for row in payload["logs"]["player_base"]:
        row["SEASON_YEAR"] = "2026-27"
    path.write_text(json.dumps(payload))
    clear_player_index_cache()

    profile = await get_player_profile("cooper-flagg")
    current, previous = profile.seasons
    assert current.advanced.gp == 2
    assert current.advanced.min == 35.0
    assert current.advanced.off_rtg == 115.0
    assert current.advanced.usg_pct == 30.0
    assert current.advanced.to_ratio == 11.0
    assert current.advanced.ast_to == 2.5
    assert current.advanced.efg_pct == 69.5
    assert previous.advanced.off_rtg is None
    assert previous.advanced.ast_to == 1.96


def test_advanced_stats_are_missing_when_totals_are_missing_or_zero():
    from app.domains.nba.player_profile import _seasons

    payload = {
        "categories": [
            {
                "name": "averages",
                "names": ["gamesPlayed", "avgMinutes"],
                "statistics": [
                    {
                        "season": {"year": 2027, "displayName": "2026-27"},
                        "teamId": "6",
                        "teamSlug": "dallas-mavericks",
                        "stats": ["1", "0"],
                    },
                    {
                        "season": {"year": 2026, "displayName": "2025-26"},
                        "teamId": "6",
                        "teamSlug": "dallas-mavericks",
                        "stats": ["1", "10"],
                    },
                ],
            },
            {
                "name": "totals",
                "names": [
                    "fieldGoalsMade-fieldGoalsAttempted",
                    "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                    "assists",
                    "turnovers",
                    "points",
                ],
                "statistics": [
                    {
                        "season": {"year": 2027, "displayName": "2026-27"},
                        "teamId": "6",
                        "teamSlug": "dallas-mavericks",
                        "stats": ["0-0", "0-0", "2", "0", "0"],
                    }
                ],
            },
        ]
    }
    current, previous = _seasons(payload)
    assert current.advanced is not None
    assert current.advanced.efg_pct is None
    assert current.advanced.ast_to is None
    assert previous.advanced is None
