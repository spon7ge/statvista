"""NFL player profile: cache stats, ESPN bio/career, scoreboard next game."""

from __future__ import annotations

import polars as pl
import pytest
from fastapi import HTTPException, Response

from app.domains.nfl.player_profile import EspnUnavailable, get_player_profile
from app.domains.nfl.routes import nfl_player_profile
from app.domains.nfl.schemas_scoreboard import NflGame, NflScoreboardResponse, NflTeam
from app.providers.espn.nfl_roster import norm_player_name

STROUD_ESPN = "4432577"
STROUD_GSIS = "00-0039163"
COLLINS_ESPN = "4258173"
COLLINS_GSIS = "00-0036554"


def _index_entry(name: str, espn_id: str, team: str, position: str) -> dict:
    return {
        "espn_id": espn_id,
        "position": position,
        "team_abbrev": team,
        "headshot_url": f"https://a.espncdn.com/i/headshots/nfl/players/full/{espn_id}.png",
        "name": name,
    }


def _index(*entries: dict) -> dict:
    return {norm_player_name(entry["name"]): entry for entry in entries}


def _qb_week(**overrides):
    row = {
        "player_id": STROUD_GSIS,
        "player_display_name": "C.J. Stroud",
        "position": "QB",
        "season": 2026,
        "week": 1,
        "season_type": "REG",
        "game_id": "2026_01_HOU_PHI",
        "team": "HOU",
        "opponent_team": "PHI",
        "completions": 20,
        "attempts": 30,
        "passing_yards": 250,
        "passing_tds": 2,
        "passing_interceptions": 0,
        "carries": 3,
        "rushing_yards": 12,
        "rushing_tds": 0,
    }
    row.update(overrides)
    return row


def _wr_week(**overrides):
    row = {
        "player_id": COLLINS_GSIS,
        "player_display_name": "Nico Collins",
        "position": "WR",
        "season": 2026,
        "week": 1,
        "season_type": "REG",
        "game_id": "2026_01_HOU_PHI",
        "team": "HOU",
        "opponent_team": "PHI",
        "receptions": 6,
        "targets": 9,
        "receiving_yards": 90,
        "receiving_tds": 1,
        "carries": 0,
        "rushing_yards": 0,
    }
    row.update(overrides)
    return row


def _stroud_weeks() -> list[dict]:
    rows = []
    for week in range(1, 17):
        away, home = ("HOU", "PHI") if week % 2 else ("IND", "HOU")
        opp = home if away == "HOU" else away
        rows.append(
            _qb_week(
                week=week,
                game_id=f"2026_{week:02d}_{away}_{home}",
                opponent_team=opp,
                passing_yards=200 + week,
            )
        )
    rows.append(
        _qb_week(
            week=19,
            season_type="POST",
            game_id="2026_19_HOU_KC",
            opponent_team="KC",
            passing_yards=310,
            attempts=34,
            completions=24,
        )
    )
    return rows


def _schedules(weeks: list[dict]) -> pl.DataFrame:
    rows = []
    for row in weeks:
        parts = str(row["game_id"]).split("_")
        away, home = parts[-2], parts[-1]
        week = int(row["week"])
        month = 9 if week <= 4 else 10 if week <= 8 else 11 if week <= 13 else 12
        day = 7 + (week % 4)
        if row["season_type"] == "POST":
            gameday = "2027-01-16"
            home_score, away_score = 17, 24
        else:
            gameday = f"2026-{month:02d}-{day:02d}"
            home_score, away_score = (20, 27) if home == "HOU" else (27, 20)
        rows.append(
            {
                "game_id": row["game_id"],
                "gameday": gameday,
                "home_team": home,
                "away_team": away,
                "home_score": home_score,
                "away_score": away_score,
            }
        )
    return pl.DataFrame(rows)


def _reg_row(player_id: str, name: str, position: str, team: str, **stats) -> dict:
    row = {
        "player_id": player_id,
        "player_display_name": name,
        "position": position,
        "recent_team": team,
        "season": 2026,
        "games": 16,
        "completions": 320,
        "attempts": 480,
        "passing_yards": 3600,
        "passing_tds": 24,
        "passing_interceptions": 8,
        "carries": 40,
        "rushing_yards": 180,
        "rushing_tds": 1,
        "receptions": 0,
        "targets": 0,
        "receiving_yards": 0,
        "receiving_tds": 0,
    }
    row.update(stats)
    return row


def _tables(*, weeks: list[dict] | None = None, missing: bool = False) -> dict:
    if missing:
        return {}
    week_rows = weeks if weeks is not None else _stroud_weeks()
    collins = [
        _wr_week(),
        _wr_week(
            week=2,
            game_id="2026_02_IND_HOU",
            opponent_team="IND",
            receiving_yards=110,
        ),
    ]
    all_weeks = week_rows + ([] if weeks is not None else collins)
    return {
        ("player_week", False): pl.DataFrame(all_weeks),
        ("player_reg", False): pl.DataFrame(
            [
                _reg_row(STROUD_GSIS, "C.J. Stroud", "QB", "HOU"),
                _reg_row(
                    COLLINS_GSIS,
                    "Nico Collins",
                    "WR",
                    "HOU",
                    games=15,
                    completions=0,
                    attempts=0,
                    passing_yards=0,
                    passing_tds=0,
                    passing_interceptions=0,
                    carries=0,
                    rushing_yards=0,
                    rushing_tds=0,
                    receptions=80,
                    targets=110,
                    receiving_yards=1100,
                    receiving_tds=7,
                ),
            ]
        ),
        ("player_post", False): pl.DataFrame(
            [
                _reg_row(
                    STROUD_GSIS,
                    "C.J. Stroud",
                    "QB",
                    "HOU",
                    games=1,
                    completions=24,
                    attempts=34,
                    passing_yards=310,
                    passing_tds=2,
                    passing_interceptions=0,
                    carries=4,
                    rushing_yards=18,
                    rushing_tds=0,
                )
            ]
        ),
        ("player_reg", True): pl.DataFrame(
            [
                _reg_row(
                    STROUD_GSIS,
                    "C.J. Stroud",
                    "QB",
                    "HOU",
                    season=2025,
                    games=17,
                    passing_yards=4100,
                )
            ]
        ),
        ("player_post", True): pl.DataFrame(
            {"player_id": [], "player_display_name": [], "games": []}
        ),
        ("rosters", False): pl.DataFrame(
            {
                "espn_id": [STROUD_ESPN, COLLINS_ESPN],
                "gsis_id": [STROUD_GSIS, COLLINS_GSIS],
                "full_name": ["C.J. Stroud", "Nico Collins"],
                "jersey_number": [7, 12],
                "position": ["QB", "WR"],
                "team": ["HOU", "HOU"],
            }
        ),
        ("schedules", False): _schedules(all_weeks),
        ("schedules", True): pl.DataFrame(
            {
                "game_id": [],
                "gameday": [],
                "home_team": [],
                "away_team": [],
                "home_score": [],
                "away_score": [],
            }
        ),
    }


def _bio(name: str, espn_id: str, team: str, team_name: str, position: str, jersey: str) -> dict:
    return {
        "athlete": {
            "id": espn_id,
            "displayName": name,
            "jersey": jersey,
            "position": {"abbreviation": position},
            "displayHeight": "6' 3\"",
            "displayWeight": "218 lbs",
            "displayDOB": "3/10/2001",
            "displayExperience": "4th Season",
            "headshot": {
                "href": f"https://a.espncdn.com/i/headshots/nfl/players/full/{espn_id}.png"
            },
            "team": {
                "id": "34",
                "abbreviation": team,
                "name": team_name,
                "shortDisplayName": team_name,
                "color": "021018",
                "alternateColor": "eb0028",
            },
        }
    }


def _qb_stats() -> dict:
    return {
        "categories": [
            {
                "name": "passing",
                "names": [
                    "gamesPlayed",
                    "completions",
                    "passingAttempts",
                    "completionPct",
                    "passingYards",
                    "passingTouchdowns",
                    "interceptions",
                    "QBRating",
                ],
                "statistics": [
                    {
                        "teamId": "34",
                        "season": {"year": 2023, "displayName": "2023"},
                        "stats": ["15", "319", "499", "63.9", "4108", "23", "5", "100.8"],
                    },
                    {
                        "teamId": "34",
                        "season": {"year": "2025", "displayName": "2025"},
                        "stats": ["17", "350", "520", "67.3", "4100", "28", "9", "99.1"],
                    },
                    {
                        "teamId": "34",
                        "season": {"year": 2026, "displayName": "2026"},
                        "stats": ["16", "320", "480", "66.7", "3600", "24", "8", "95.5"],
                    },
                ],
                "totals": ["48", "989", "1499", "66.0", "11808", "75", "22", "98.0"],
            },
            {
                "name": "rushing",
                "names": [
                    "gamesPlayed",
                    "rushingAttempts",
                    "rushingYards",
                    "rushingTouchdowns",
                ],
                "statistics": [
                    {
                        "teamId": "34",
                        "season": {"year": 2023, "displayName": "2023"},
                        "stats": ["15", "39", "167", "3"],
                    },
                    {
                        "teamId": "34",
                        "season": {"year": 2025, "displayName": "2025"},
                        "stats": ["17", "40", "190", "2"],
                    },
                    {
                        "teamId": "34",
                        "season": {"year": 2026, "displayName": "2026"},
                        "stats": ["16", "40", "180", "1"],
                    },
                ],
                "totals": ["48", "119", "537", "6"],
            },
        ]
    }


def _wr_stats() -> dict:
    return {
        "categories": [
            {
                "name": "receiving",
                "names": [
                    "gamesPlayed",
                    "receptions",
                    "receivingTargets",
                    "receivingYards",
                    "yardsPerReception",
                    "receivingTouchdowns",
                ],
                "statistics": [
                    {
                        "teamId": "34",
                        "season": {"year": 2026, "displayName": "2026"},
                        "stats": ["15", "80", "110", "1100", "13.8", "7"],
                    }
                ],
                "totals": ["40", "200", "280", "2800", "14.0", "18"],
            }
        ]
    }


def _empty_board(date_et: str = "2026-12-23") -> NflScoreboardResponse:
    return NflScoreboardResponse(date=date_et, games=[], fetched_at="2026-12-23T00:00:00")


def _game(away: str, home: str, status: str = "scheduled") -> NflGame:
    return NflGame(
        id=f"{away}-{home}",
        espn_event_id="401772001",
        status=status,  # type: ignore[arg-type]
        status_label=status,
        away=NflTeam(abbrev=away, name=away),
        home=NflTeam(abbrev=home, name=home),
        start_time_et="1:00 PM ET",
    )


async def _world(
    monkeypatch,
    *,
    index: dict | None = None,
    tables: dict | None = None,
    espn_down: bool = False,
    bios: dict | None = None,
    stats: dict | None = None,
):
    roster = index if index is not None else _index(
        _index_entry("C.J. Stroud", STROUD_ESPN, "HOU", "QB"),
        _index_entry("Nico Collins", COLLINS_ESPN, "HOU", "WR"),
    )
    cache = tables if tables is not None else _tables()
    bio_payloads = bios or {
        STROUD_ESPN: _bio("C.J. Stroud", STROUD_ESPN, "HOU", "Texans", "QB", "7"),
        COLLINS_ESPN: _bio("Nico Collins", COLLINS_ESPN, "HOU", "Texans", "WR", "12"),
    }
    stats_payloads = stats or {STROUD_ESPN: _qb_stats(), COLLINS_ESPN: _wr_stats()}

    def load(name: str, *, previous: bool = False):
        if not cache:
            raise FileNotFoundError(name)
        key = (name, previous)
        if key not in cache:
            raise FileNotFoundError(name)
        return cache[key]

    async def fake_index():
        if espn_down:
            raise RuntimeError("espn down")
        return roster

    async def fake_json(key, url, **kwargs):
        if espn_down:
            raise RuntimeError("espn down")
        if "/athletes/" in url:
            espn_id = url.rstrip("/").split("/athletes/")[1].split("/")[0]
            if url.endswith("/stats"):
                return stats_payloads.get(espn_id) or {"categories": []}
            return bio_payloads[espn_id]
        if url.endswith("/roster"):
            return {"athletes": []}
        raise AssertionError(url)

    async def empty_today():
        return _empty_board()

    async def empty_date(date_et: str):
        return _empty_board(date_et)

    monkeypatch.setattr("app.domains.nfl.player_slug.load_nfl_table", load)
    monkeypatch.setattr("app.domains.nfl.player_slug.get_nfl_player_index", fake_index)
    monkeypatch.setattr("app.domains.nfl.player_profile.load_nfl_table", load, raising=False)
    monkeypatch.setattr("app.domains.nfl.player_profile.get_json", fake_json, raising=False)
    monkeypatch.setattr(
        "app.domains.nfl.player_profile.get_today_scoreboard",
        empty_today,
        raising=False,
    )
    monkeypatch.setattr(
        "app.domains.nfl.player_profile.get_scoreboard_for_date",
        empty_date,
        raising=False,
    )
    monkeypatch.setattr(
        "app.domains.nfl.player_profile.slate_et_date",
        lambda: "2026-12-23",
        raising=False,
    )
    monkeypatch.setattr(
        "app.domains.nfl.player_profile.nfl_logs_status",
        lambda: {"season": 2026, "fetched_at": 1.0, "age_hours": 1.0, "rows": {}},
        raising=False,
    )


async def test_known_slug_returns_bio_team_and_headshot(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("cj-stroud")
    assert profile.name == "C.J. Stroud"
    assert profile.team_abbrev == "HOU"
    assert profile.headshot_url.endswith("/players/full/4432577.png")
    assert profile.bio is not None
    assert profile.bio.position == "QB"


async def test_profile_exposes_espn_team_colors(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("cj-stroud")
    assert profile.team_color == "#021018"
    assert profile.team_alternate_color == "#eb0028"


async def test_qb_season_uses_passing_fields(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("cj-stroud")
    assert profile.position_group == "qb"
    assert profile.season is not None
    assert profile.season.pass_yds is not None


async def test_last_five_includes_playoffs_season_does_not(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("cj-stroud")
    assert profile.games[0].week == 19
    assert profile.season is not None
    assert profile.season.gp == 16
    assert len(profile.games) == 17
    assert [game.week for game in profile.games] == [19, *range(16, 0, -1)]
    assert profile.l10 is not None
    assert profile.l10.gp == 10
    # Weeks 7-16: passing yards 207 through 216.
    assert profile.l10.pass_yds == 2115
    assert profile.season.pass_yds == 3336


async def test_unknown_slug_404(monkeypatch):
    await _world(monkeypatch)
    with pytest.raises(LookupError):
        await get_player_profile("nobody-here")
    with pytest.raises(HTTPException) as err:
        await nfl_player_profile("nobody-here", Response())
    assert err.value.status_code == 404
    assert err.value.detail == "Player not found"


async def test_wr_season_uses_receiving_fields(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("nico-collins")
    assert profile.position_group == "wr"
    assert profile.season is not None
    assert profile.season.rec is not None
    assert profile.season.rec_yds is not None
    assert profile.season.tgt is not None


async def test_missing_cache_still_returns_espn_bio(monkeypatch):
    await _world(monkeypatch, tables={})
    profile = await get_player_profile("cj-stroud")
    assert profile.name == "C.J. Stroud"
    assert profile.bio is not None
    assert profile.bio.position == "QB"
    assert profile.season is None
    assert profile.l10 is None
    assert profile.games == []
    assert profile.splits == []


async def test_espn_down_without_cache_match_is_502(monkeypatch):
    await _world(monkeypatch, tables={}, espn_down=True, index={})
    with pytest.raises(EspnUnavailable):
        await get_player_profile("cj-stroud")
    with pytest.raises(HTTPException) as err:
        await nfl_player_profile("cj-stroud", Response())
    assert err.value.status_code == 502
    assert err.value.detail == "Player is temporarily unavailable"


async def test_ambiguous_slug_404(monkeypatch):
    tables = _tables()
    tables[("player_week", False)] = pl.DataFrame(
        [
            _qb_week(player_display_name="Josh Allen Jr.", player_id="00-1"),
            _qb_week(player_display_name="Josh Allen Sr.", player_id="00-2"),
        ]
    )
    await _world(
        monkeypatch,
        tables=tables,
        index=_index(
            _index_entry("Josh Allen Jr.", "1", "BUF", "QB"),
            _index_entry("Josh Allen Sr.", "2", "BUF", "QB"),
        ),
        bios={},
        stats={},
    )
    with pytest.raises(LookupError):
        await get_player_profile("josh-allen")
    with pytest.raises(HTTPException) as err:
        await nfl_player_profile("josh-allen", Response())
    assert err.value.status_code == 404
    assert err.value.detail == "Player not found"


async def test_identical_display_names_are_404(monkeypatch):
    wr_gsis = "00-0036322"
    lb_gsis = "00-0041075"
    tables = _tables()
    tables[("player_week", False)] = pl.DataFrame(
        _stroud_weeks()
        + [
            _wr_week(
                player_id=wr_gsis,
                player_display_name="Justin Jefferson",
                team="MIN",
                receiving_yards=140,
            ),
            _wr_week(
                player_id=lb_gsis,
                player_display_name="Justin Jefferson",
                team="CLE",
                position="LB",
                receiving_yards=0,
            ),
        ]
    )
    tables[("rosters", False)] = pl.DataFrame(
        {
            "espn_id": [STROUD_ESPN, COLLINS_ESPN, "4262921", "4429205"],
            "gsis_id": [STROUD_GSIS, COLLINS_GSIS, wr_gsis, lb_gsis],
            "full_name": [
                "C.J. Stroud",
                "Nico Collins",
                "Justin Jefferson",
                "Justin Jefferson",
            ],
            "jersey_number": [7, 12, 18, 99],
            "position": ["QB", "WR", "WR", "LB"],
            "team": ["HOU", "HOU", "MIN", "CLE"],
        }
    )
    # ESPN name index can keep only one colliding roster hit; cache ids still
    # prove two players share justin-jefferson.
    index = _index(
        _index_entry("C.J. Stroud", STROUD_ESPN, "HOU", "QB"),
        _index_entry("Nico Collins", COLLINS_ESPN, "HOU", "WR"),
        _index_entry("Justin Jefferson", "4429205", "CLE", "LB"),
    )
    await _world(monkeypatch, tables=tables, index=index, bios={}, stats={})
    with pytest.raises(LookupError):
        await get_player_profile("justin-jefferson")
    with pytest.raises(HTTPException) as err:
        await nfl_player_profile("justin-jefferson", Response())
    assert err.value.status_code == 404
    assert err.value.detail == "Player not found"
    stroud = await get_player_profile("cj-stroud")
    assert stroud.name == "C.J. Stroud"
    assert stroud.slug == "cj-stroud"


async def test_identical_display_names_are_404_when_espn_is_down(monkeypatch):
    wr_gsis = "00-0036322"
    lb_gsis = "00-0041075"
    tables = _tables()
    tables[("player_week", False)] = pl.DataFrame(
        [
            _wr_week(player_id=wr_gsis, player_display_name="Justin Jefferson", team="MIN"),
            _wr_week(player_id=lb_gsis, player_display_name="Justin Jefferson", team="CLE"),
        ]
    )
    await _world(
        monkeypatch,
        tables=tables,
        index={},
        espn_down=True,
        bios={},
        stats={},
    )
    with pytest.raises(LookupError):
        await get_player_profile("justin-jefferson")
    with pytest.raises(HTTPException) as err:
        await nfl_player_profile("justin-jefferson", Response())
    assert err.value.status_code == 404
    assert err.value.detail == "Player not found"


@pytest.mark.parametrize(
    ("cached_team", "scoreboard_team", "opp"),
    [("JAC", "JAX", "TEN"), ("WAS", "WSH", "DAL"), ("LA", "LAR", "SF")],
)
async def test_next_game_canonicalizes_team_aliases(
    monkeypatch, cached_team, scoreboard_team, opp
):
    await _world(monkeypatch)
    monkeypatch.setattr(
        "app.domains.nfl.player_profile._team",
        lambda *_args, **_kwargs: (cached_team, "Team"),
    )

    async def today():
        return NflScoreboardResponse(
            date="2026-12-23",
            games=[_game(scoreboard_team, opp, "live")],
            fetched_at="2026-12-23T00:00:00",
        )

    monkeypatch.setattr("app.domains.nfl.player_profile.get_today_scoreboard", today)
    profile = await get_player_profile("cj-stroud")
    assert profile.next_game is not None
    assert profile.next_game.opp == opp
    assert profile.next_game.home_away == "away"
    assert profile.next_game.status == "live"


async def test_espn_id_joins_through_roster_map(monkeypatch):
    weeks = [
        _qb_week(player_display_name="Different Cache Name", passing_yards=277),
    ]
    tables = _tables(weeks=weeks)
    tables[("player_week", False)] = pl.DataFrame(weeks)
    await _world(monkeypatch, tables=tables)
    profile = await get_player_profile("cj-stroud")
    assert profile.season is not None
    assert profile.season.pass_yds == 277


async def test_games_include_schedule_date_home_away_and_scores(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("cj-stroud")
    latest = profile.games[0]
    assert latest.week == 19
    assert latest.date == "2027-01-16"
    assert latest.home_away == "away"
    assert latest.opp == "KC"
    assert latest.team_score == 24
    assert latest.opp_score == 17
    assert latest.wl == "W"


async def test_splits_cover_regular_season_groups(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("cj-stroud")
    titles = [group.title for group in profile.splits]
    assert "Overall" in titles
    assert "Location" in titles
    assert "Result" in titles
    overall = profile.splits[0].rows[0]
    assert overall.gp == 16


async def test_stats_tab_uses_cache_then_older_espn_seasons(monkeypatch):
    await _world(monkeypatch)
    profile = await get_player_profile("cj-stroud")
    labels = [row.label for row in profile.seasons]
    assert labels[0] == "2026"
    assert "2025" in labels
    assert "2023" in labels
    current = profile.seasons[0]
    # Regular-season 3600 plus the cached playoff row at 310.
    assert current.pass_yds == 3910
    assert current.gp == 17
    previous = next(row for row in profile.seasons if row.label == "2025")
    assert previous.pass_yds == 4100
    older = next(row for row in profile.seasons if row.label == "2023")
    assert older.pass_yds == 4108
    assert profile.career is not None
    assert profile.career.gp == 48
    assert profile.career.pass_yds == 11808


async def test_profile_cache_header(monkeypatch):
    await _world(monkeypatch)
    response = Response()
    profile = await nfl_player_profile("cj-stroud", response)
    assert profile.slug == "cj-stroud"
    assert response.headers["Cache-Control"] == "private, max-age=300"


def _espn_index_without_roster_only_guy() -> dict:
    return _index(
        _index_entry("C.J. Stroud", STROUD_ESPN, "HOU", "QB"),
        _index_entry("Nico Collins", COLLINS_ESPN, "HOU", "WR"),
    )


def _empty_week_tables() -> dict:
    tables = _tables(weeks=[])
    tables[("player_week", False)] = pl.DataFrame(
        {"player_id": [], "player_display_name": []}
    )
    tables[("player_reg", False)] = pl.DataFrame(
        {"player_id": [], "player_display_name": []}
    )
    tables[("rosters", False)] = pl.DataFrame(
        {"espn_id": [], "gsis_id": [], "full_name": []}
    )
    return tables


async def test_slug_lookup_reads_player_reg_when_espn_lacks_name(monkeypatch):
    tables = _empty_week_tables()
    tables[("player_reg", False)] = pl.DataFrame(
        [_reg_row("00-0099999", "Roster Only Guy", "WR", "HOU")]
    )
    await _world(
        monkeypatch,
        tables=tables,
        index=_espn_index_without_roster_only_guy(),
    )
    profile = await get_player_profile("roster-only-guy")
    assert profile.slug == "roster-only-guy"


async def test_slug_lookup_reads_rosters_full_name_when_espn_lacks_name(monkeypatch):
    tables = _empty_week_tables()
    tables[("rosters", False)] = pl.DataFrame(
        {
            "espn_id": ["999"],
            "gsis_id": ["00-0099999"],
            "full_name": ["Roster Only Guy"],
        }
    )
    await _world(
        monkeypatch,
        tables=tables,
        index=_espn_index_without_roster_only_guy(),
    )
    profile = await get_player_profile("roster-only-guy")
    assert profile.slug == "roster-only-guy"


async def test_slug_lookup_misses_when_cache_and_espn_lack_name(monkeypatch):
    await _world(
        monkeypatch,
        tables=_empty_week_tables(),
        index=_espn_index_without_roster_only_guy(),
    )
    with pytest.raises(LookupError):
        await get_player_profile("roster-only-guy")


async def test_espn_fills_current_season_when_player_reg_is_missing(monkeypatch):
    tables = _tables()
    tables[("player_reg", False)] = pl.DataFrame(
        {
            "player_id": [],
            "player_display_name": [],
            "games": [],
            "passing_yards": [],
        }
    )
    tables[("player_post", False)] = pl.DataFrame(
        {"player_id": [], "player_display_name": [], "games": []}
    )
    await _world(monkeypatch, tables=tables)
    profile = await get_player_profile("cj-stroud")
    labels = [row.label for row in profile.seasons]
    assert "2026" in labels
    assert "2025" in labels
    current = next(row for row in profile.seasons if row.label == "2026")
    previous = next(row for row in profile.seasons if row.label == "2025")
    assert current.pass_yds == 3600
    assert previous.pass_yds == 4100


async def test_stats_tab_uses_week_player_id_when_espn_join_misses(monkeypatch):
    tables = _tables()
    tables[("rosters", False)] = pl.DataFrame(
        {
            "espn_id": [],
            "gsis_id": [],
            "full_name": [],
            "jersey_number": [],
            "position": [],
            "team": [],
        }
    )
    await _world(monkeypatch, tables=tables)
    profile = await get_player_profile("cj-stroud")
    labels = [row.label for row in profile.seasons]
    assert labels[0] == "2026"
    current = profile.seasons[0]
    # Cache regular-season 3600 plus playoff 310. ESPN current-season fill is 3600.
    assert current.pass_yds == 3910
    assert current.gp == 17
    previous = next(row for row in profile.seasons if row.label == "2025")
    assert previous.pass_yds == 4100


@pytest.mark.asyncio
async def test_nfl_advanced_stats_follow_each_seasons_source(monkeypatch):
    tables = _tables()
    current = _reg_row(
        STROUD_GSIS,
        "C.J. Stroud",
        "QB",
        "HOU",
        passing_epa=80.0,
        passing_cpoe=2.0,
        sacks_suffered=30,
    )
    post = _reg_row(
        STROUD_GSIS,
        "C.J. Stroud",
        "QB",
        "HOU",
        games=1,
        completions=24,
        attempts=34,
        passing_yards=310,
        passing_tds=2,
        passing_interceptions=0,
        passing_epa=10.0,
        passing_cpoe=2.0,
        sacks_suffered=2,
    )
    receiver = _reg_row(
        COLLINS_GSIS,
        "Nico Collins",
        "WR",
        "HOU",
        games=15,
        receptions=80,
        targets=110,
        receiving_yards=1100,
        receiving_tds=7,
        receiving_epa=20.0,
        target_share=0.25,
    )
    tables[("player_reg", False)] = pl.DataFrame([current, receiver])
    tables[("player_post", False)] = pl.DataFrame([post])
    await _world(monkeypatch, tables=tables)

    qb = await get_player_profile("cj-stroud")
    seasons = {row.label: row for row in qb.seasons}
    advanced = seasons["2026"].advanced
    assert advanced is not None
    # Current cached seasons combine regular season and playoffs.
    assert advanced.pass_yards_per_att == round(3910 / 514, 1)
    assert advanced.pass_td_pct == round(26 / 514 * 100, 1)
    assert advanced.pass_int_pct == round(8 / 514 * 100, 1)
    assert advanced.sack_pct == round(32 / (514 + 32) * 100, 1)
    assert advanced.epa == 90.0
    assert advanced.cpoe == 2.0

    older = seasons["2023"].advanced
    assert older is not None
    assert older.pass_yards_per_att == round(4108 / 499, 1)
    assert older.pass_td_pct == round(23 / 499 * 100, 1)
    assert older.epa is None
    assert older.cpoe is None

    wr = await get_player_profile("nico-collins")
    receiving = wr.seasons[0].advanced
    assert receiving is not None
    assert receiving.catch_pct == round(80 / 110 * 100, 1)
    assert receiving.rec_yards_per_target == 10.0
    assert receiving.target_share == 25.0
    assert receiving.epa == 20.0
