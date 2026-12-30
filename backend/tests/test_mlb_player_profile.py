"""MLB player profile: slug resolve, hitting/pitching stats, L10, full game logs."""

from __future__ import annotations

from fastapi import HTTPException, Response

from app.domains.mlb.player_profile import get_player_profile
from app.domains.mlb.player_slug import player_slug
from app.domains.mlb.routes import mlb_player_profile
from app.providers.mlb_stats.people import MlbStatsRequestError


JUDGE_ID = 592450
COLE_ID = 543037
OHTANI_ID = 660271
WITT_ID = 677951
WITT_SR_ID = 124492


def _person(**overrides):
    person = {
        "id": JUDGE_ID,
        "fullName": "Aaron Judge",
        "active": True,
        "primaryNumber": "99",
        "primaryPosition": {"abbreviation": "RF", "type": "Outfielder", "name": "Outfielder"},
        "birthDate": "1992-04-26",
        "currentAge": 34,
        "height": "6' 7\"",
        "weight": 282,
        "mlbDebutDate": "2016-08-13",
        "batSide": {"code": "R"},
        "pitchHand": {"code": "R"},
        "currentTeam": {
            "id": 147,
            "name": "New York Yankees",
            "abbreviation": "NYY",
        },
    }
    person.update(overrides)
    return person


def _hitting_game(
    date: str,
    *,
    game_type: str = "R",
    opp: str = "BOS",
    home: bool = True,
    win: bool = True,
    hits: int = 2,
    at_bats: int = 4,
    home_runs: int = 1,
    rbi: int = 2,
    stolen_bases: int = 0,
    runs: int = 1,
    walks: int = 1,
    strikeouts: int = 1,
    doubles: int = 0,
    triples: int = 0,
):
    return {
        "date": date,
        "gameType": game_type,
        "isHome": home,
        "isWin": win,
        "opponent": {"abbreviation": opp, "name": opp},
        "team": {"abbreviation": "NYY", "id": 147, "name": "New York Yankees"},
        "stat": {
            "gamesPlayed": 1,
            "atBats": at_bats,
            "runs": runs,
            "hits": hits,
            "doubles": doubles,
            "triples": triples,
            "homeRuns": home_runs,
            "rbi": rbi,
            "baseOnBalls": walks,
            "strikeOuts": strikeouts,
            "stolenBases": stolen_bases,
            "plateAppearances": at_bats + walks,
            "hitByPitch": 0,
            "sacFlies": 0,
        },
    }


def _pitching_game(
    date: str,
    *,
    game_type: str = "R",
    opp: str = "BOS",
    home: bool = True,
    win: bool = True,
    innings: str = "6.0",
    strikeouts: int = 8,
    hits: int = 4,
    earned_runs: int = 1,
    walks: int = 1,
    wins: int = 1,
    losses: int = 0,
    saves: int = 0,
):
    return {
        "date": date,
        "gameType": game_type,
        "isHome": home,
        "isWin": win,
        "opponent": {"abbreviation": opp, "name": opp},
        "team": {"abbreviation": "NYY", "id": 147, "name": "New York Yankees"},
        "stat": {
            "gamesPlayed": 1,
            "inningsPitched": innings,
            "strikeOuts": strikeouts,
            "hits": hits,
            "earnedRuns": earned_runs,
            "baseOnBalls": walks,
            "homeRuns": 0,
            "wins": wins,
            "losses": losses,
            "saves": saves,
            "gamesStarted": 1,
        },
    }


def _season_hitting_stat(**overrides):
    stat = {
        "gamesPlayed": 140,
        "atBats": 500,
        "runs": 100,
        "hits": 150,
        "doubles": 25,
        "triples": 1,
        "homeRuns": 40,
        "rbi": 110,
        "baseOnBalls": 90,
        "strikeOuts": 150,
        "stolenBases": 8,
        "avg": ".300",
        "obp": ".400",
        "slg": ".580",
        "ops": ".980",
        "plateAppearances": 600,
    }
    stat.update(overrides)
    return stat


def _season_pitching_stat(**overrides):
    stat = {
        "gamesPlayed": 30,
        "gamesStarted": 30,
        "wins": 14,
        "losses": 6,
        "saves": 0,
        "inningsPitched": "180.0",
        "strikeOuts": 200,
        "hits": 140,
        "earnedRuns": 50,
        "baseOnBalls": 40,
        "era": "2.50",
        "whip": "1.00",
        "strikeoutsPer9Inn": "10.00",
        "walksPer9Inn": "2.00",
    }
    stat.update(overrides)
    return stat


class FakeMlbStats:
    def __init__(self):
        self.people_by_query: dict[str, list[dict]] = {
            "aaron judge": [_person()],
            "gerrit cole": [
                _person(
                    id=COLE_ID,
                    fullName="Gerrit Cole",
                    primaryNumber="45",
                    primaryPosition={
                        "abbreviation": "P",
                        "type": "Pitcher",
                        "name": "Pitcher",
                    },
                    birthDate="1990-09-08",
                    mlbDebutDate="2013-06-11",
                    height="6' 4\"",
                    weight=220,
                )
            ],
            "shohei ohtani": [
                _person(
                    id=OHTANI_ID,
                    fullName="Shohei Ohtani",
                    primaryNumber="17",
                    primaryPosition={
                        "abbreviation": "TWP",
                        "type": "Two-Way Player",
                        "name": "Two-Way Player",
                    },
                    birthDate="1994-07-05",
                    mlbDebutDate="2018-03-29",
                    currentTeam={
                        "id": 119,
                        "name": "Los Angeles Dodgers",
                        "abbreviation": "LAD",
                    },
                )
            ],
            "bobby witt": [
                _person(
                    id=WITT_SR_ID,
                    fullName="Bobby Witt",
                    active=False,
                    primaryNumber="15",
                ),
                _person(
                    id=WITT_ID,
                    fullName="Bobby Witt Jr.",
                    active=True,
                    primaryNumber="7",
                    primaryPosition={
                        "abbreviation": "SS",
                        "type": "Infielder",
                        "name": "Shortstop",
                    },
                    currentTeam={
                        "id": 118,
                        "name": "Kansas City Royals",
                        "abbreviation": "KC",
                    },
                ),
            ],
            "bobby witt jr": [
                _person(
                    id=WITT_ID,
                    fullName="Bobby Witt Jr.",
                    active=True,
                    primaryNumber="7",
                    currentTeam={
                        "id": 118,
                        "name": "Kansas City Royals",
                        "abbreviation": "KC",
                    },
                )
            ],
        }
        self.people_by_id = {
            JUDGE_ID: _person(),
            COLE_ID: self.people_by_query["gerrit cole"][0],
            OHTANI_ID: self.people_by_query["shohei ohtani"][0],
            WITT_ID: self.people_by_query["bobby witt jr"][0],
        }
        self.hitting_logs = {
            JUDGE_ID: [
                _hitting_game("2026-09-20", opp="BOS", hits=3, home_runs=2, rbi=4),
                _hitting_game("2026-09-18", opp="TB", home=False, win=False, hits=1, home_runs=0, rbi=0),
                _hitting_game("2026-09-16", opp="TOR", hits=2, home_runs=1, rbi=1),
                _hitting_game("2026-09-14", opp="BAL", hits=0, home_runs=0, rbi=0, at_bats=3),
                _hitting_game("2026-09-12", opp="NYY", hits=1, home_runs=0, rbi=1),
                _hitting_game("2026-09-10", opp="CLE", hits=2, home_runs=1, rbi=2),
                _hitting_game("2026-10-05", game_type="D", opp="CLE", hits=1, home_runs=0, rbi=1),
                _hitting_game("2026-03-10", game_type="S", opp="PHI", hits=4, home_runs=2, rbi=5),
            ],
            OHTANI_ID: [
                _hitting_game("2026-09-19", opp="SF", hits=2, home_runs=1, rbi=3),
            ],
            WITT_ID: [_hitting_game("2026-09-01", opp="MIN")],
        }
        self.pitching_logs = {
            COLE_ID: [
                _pitching_game("2026-09-19", innings="7.0", strikeouts=10, earned_runs=1),
                _pitching_game("2026-09-13", opp="TB", innings="6.0", strikeouts=7, earned_runs=2, wins=0, losses=1, win=False),
                _pitching_game("2026-09-07", opp="TOR", innings="5.1", strikeouts=6, earned_runs=3),
                _pitching_game("2026-09-01", opp="BAL", innings="6.2", strikeouts=9, earned_runs=2),
                _pitching_game("2026-08-26", opp="BOS", innings="7.0", strikeouts=8, earned_runs=1),
                _pitching_game("2026-08-20", opp="CLE", innings="6.0", strikeouts=5, earned_runs=2),
                _pitching_game("2026-10-08", game_type="L", opp="HOU", innings="5.0", strikeouts=4, earned_runs=2),
                _pitching_game("2026-03-05", game_type="S", opp="PHI", innings="3.0", strikeouts=4, earned_runs=1),
            ],
            OHTANI_ID: [
                _pitching_game("2026-09-15", opp="SF", innings="5.0", strikeouts=7, earned_runs=1),
            ],
        }
        self.hitting_season = {
            JUDGE_ID: _season_hitting_stat(),
            OHTANI_ID: _season_hitting_stat(homeRuns=45, rbi=100, avg=".290"),
            WITT_ID: _season_hitting_stat(avg=".280", homeRuns=20, rbi=80),
        }
        self.pitching_season = {
            COLE_ID: _season_pitching_stat(),
            OHTANI_ID: _season_pitching_stat(inningsPitched="80.0", strikeOuts=100, era="3.10", whip="1.10"),
        }
        self.hitting_career = {
            JUDGE_ID: _season_hitting_stat(gamesPlayed=1100, avg=".290", homeRuns=350, rbi=900),
            OHTANI_ID: _season_hitting_stat(avg=".275", homeRuns=250, rbi=700),
            WITT_ID: _season_hitting_stat(avg=".285", homeRuns=80, rbi=300),
        }
        self.pitching_career = {
            COLE_ID: _season_pitching_stat(era="3.20", whip="1.10", strikeOuts=2000, inningsPitched="1800.0"),
            OHTANI_ID: _season_pitching_stat(era="3.00", whip="1.05", strikeOuts=700, inningsPitched="600.0"),
        }
        self.hitting_year_by_year = {
            JUDGE_ID: [
                {"season": "2026", "team": {"abbreviation": "NYY"}, "stat": _season_hitting_stat()},
                {"season": "2025", "team": {"abbreviation": "NYY"}, "stat": _season_hitting_stat(avg=".280", homeRuns=35)},
            ],
            OHTANI_ID: [
                {"season": "2026", "team": {"abbreviation": "LAD"}, "stat": _season_hitting_stat(avg=".290")},
            ],
            WITT_ID: [
                {"season": "2026", "team": {"abbreviation": "KC"}, "stat": _season_hitting_stat(avg=".280")},
            ],
        }
        self.pitching_year_by_year = {
            COLE_ID: [
                {"season": "2026", "team": {"abbreviation": "NYY"}, "stat": _season_pitching_stat()},
                {"season": "2025", "team": {"abbreviation": "NYY"}, "stat": _season_pitching_stat(era="3.10")},
            ],
            OHTANI_ID: [
                {"season": "2026", "team": {"abbreviation": "LAD"}, "stat": _season_pitching_stat(era="3.10")},
            ],
        }
        self.hitting_splits = {
            JUDGE_ID: {
                "h": _season_hitting_stat(avg=".320", homeRuns=22),
                "a": _season_hitting_stat(avg=".280", homeRuns=18),
                "vl": _season_hitting_stat(avg=".310"),
                "vr": _season_hitting_stat(avg=".295"),
            }
        }
        self.pitching_splits = {
            COLE_ID: {
                "h": _season_pitching_stat(era="2.20"),
                "a": _season_pitching_stat(era="2.80"),
            }
        }
        self.fail_search = False
        self.fail_all = False

    async def search_people(self, query: str) -> list[dict]:
        if self.fail_all or self.fail_search:
            raise MlbStatsRequestError("stats down")
        return list(self.people_by_query.get(query.strip().lower(), []))

    async def fetch_person(self, person_id: int) -> dict:
        if self.fail_all:
            raise MlbStatsRequestError("stats down")
        person = self.people_by_id.get(person_id)
        if person is None:
            raise MlbStatsRequestError("missing person")
        return person

    async def fetch_stats(self, person_id: int, *, stats: str, group: str, season: int | None = None):
        if self.fail_all:
            raise MlbStatsRequestError("stats down")
        if stats == "gameLog" and group == "hitting":
            return list(self.hitting_logs.get(person_id, []))
        if stats == "gameLog" and group == "pitching":
            return list(self.pitching_logs.get(person_id, []))
        if stats == "season" and group == "hitting":
            row = self.hitting_season.get(person_id)
            return [{"stat": row, "season": str(season)}] if row else []
        if stats == "season" and group == "pitching":
            row = self.pitching_season.get(person_id)
            return [{"stat": row, "season": str(season)}] if row else []
        if stats == "career" and group == "hitting":
            row = self.hitting_career.get(person_id)
            return [{"stat": row}] if row else []
        if stats == "career" and group == "pitching":
            row = self.pitching_career.get(person_id)
            return [{"stat": row}] if row else []
        if stats == "yearByYear" and group == "hitting":
            return list(self.hitting_year_by_year.get(person_id, []))
        if stats == "yearByYear" and group == "pitching":
            return list(self.pitching_year_by_year.get(person_id, []))
        if stats == "statSplits" and group == "hitting":
            return [
                {"stat": stat, "split": {"code": code}}
                for code, stat in (self.hitting_splits.get(person_id) or {}).items()
            ]
        if stats == "statSplits" and group == "pitching":
            return [
                {"stat": stat, "split": {"code": code}}
                for code, stat in (self.pitching_splits.get(person_id) or {}).items()
            ]
        return []


def _patch_stats(monkeypatch, fake: FakeMlbStats | None = None) -> FakeMlbStats:
    fake = fake or FakeMlbStats()
    monkeypatch.setattr("app.domains.mlb.player_profile.search_people", fake.search_people)
    monkeypatch.setattr("app.domains.mlb.player_profile.fetch_person", fake.fetch_person)
    monkeypatch.setattr("app.domains.mlb.player_profile.fetch_player_stats", fake.fetch_stats)
    monkeypatch.setattr(
        "app.domains.mlb.player_profile.get_mlb_player_index",
        _empty_index,
    )
    monkeypatch.setattr(
        "app.domains.mlb.player_profile.current_mlb_season_year",
        lambda: 2026,
    )
    return fake


async def _empty_index():
    return {}


def test_player_slug_matches_nba_rule():
    assert player_slug("Aaron Judge") == "aaron-judge"
    assert player_slug("Bobby Witt Jr.") == "bobby-witt-jr"
    assert player_slug("José Ramírez") == "jose-ramirez"


async def test_slug_resolves_aaron_judge(monkeypatch):
    _patch_stats(monkeypatch)
    profile = await get_player_profile("aaron-judge")
    assert profile.name == "Aaron Judge"
    assert profile.slug == "aaron-judge"
    assert profile.team_abbrev == "NYY"
    assert profile.role == "hitting"


async def test_team_abbrev_from_name_when_hydrate_omits_it(monkeypatch):
    fake = FakeMlbStats()
    person = fake.people_by_id[JUDGE_ID]
    person["currentTeam"] = {"id": 147, "name": "New York Yankees"}
    _patch_stats(monkeypatch, fake)
    profile = await get_player_profile("aaron-judge")
    assert profile.team_abbrev == "NYY"
    assert profile.team_name == "Yankees"
    assert profile.team_color is not None


async def test_season_and_game_opponents_from_team_name(monkeypatch):
    fake = FakeMlbStats()
    fake.hitting_year_by_year[JUDGE_ID] = [
        {
            "season": "2026",
            "team": {"id": 147, "name": "New York Yankees"},
            "stat": _season_hitting_stat(),
        }
    ]
    fake.hitting_logs[JUDGE_ID] = [
        {
            **_hitting_game("2026-09-20"),
            "opponent": {"id": 137, "name": "San Francisco Giants"},
        }
    ]
    _patch_stats(monkeypatch, fake)
    profile = await get_player_profile("aaron-judge")
    assert profile.seasons[0].team_abbrev == "NYY"
    assert profile.games[0].opp == "SF"


async def test_jr_suffix_prefers_active_son(monkeypatch):
    _patch_stats(monkeypatch)
    profile = await get_player_profile("bobby-witt")
    assert profile.name == "Bobby Witt Jr."
    assert profile.slug == "bobby-witt-jr"


async def test_unknown_player_is_404(monkeypatch):
    _patch_stats(monkeypatch)
    try:
        await get_player_profile("nobody-here")
        raise AssertionError("expected LookupError")
    except LookupError:
        pass
    try:
        await mlb_player_profile("nobody-here", Response())
        raise AssertionError("expected 404")
    except HTTPException as exc:
        assert exc.status_code == 404


async def test_invalid_slug_is_rejected():
    try:
        await mlb_player_profile("../etc/passwd", Response())
        raise AssertionError("expected validation error")
    except HTTPException as extra:
        assert extra.status_code in {404, 422}
    except Exception as extra:
        # FastAPI Path validation may raise RequestValidationError before the handler.
        assert extra.__class__.__name__ in {"RequestValidationError", "ValidationError"}


async def test_hitting_profile_season_career_and_bio(monkeypatch):
    _patch_stats(monkeypatch)
    profile = await get_player_profile("aaron-judge")
    assert profile.bio is not None
    assert profile.bio.position == "RF"
    assert profile.bio.jersey == "99"
    assert profile.bio.birth_date == "1992-04-26"
    assert profile.season is not None
    assert profile.season.label == "2026"
    assert profile.season.avg == 0.3
    assert profile.season.hr == 40
    assert profile.season.rbi == 110
    assert profile.career is not None
    assert profile.career.hr == 350
    assert profile.career.avg == 0.29
    assert [row.label for row in profile.seasons] == ["2026", "2025"]
    groups = {group.title: group for group in profile.splits}
    assert "Location" in groups
    location = {row.label: row for row in groups["Location"].rows}
    assert location["Home"].avg == 0.32
    assert location["Away"].avg == 0.28
    assert "Platoon" in groups


async def test_pitching_profile_uses_pitching_stats(monkeypatch):
    _patch_stats(monkeypatch)
    profile = await get_player_profile("gerrit-cole")
    assert profile.role == "pitching"
    assert profile.season is not None
    assert profile.season.era == 2.5
    assert profile.season.whip == 1.0
    assert profile.season.so == 200
    assert profile.career is not None
    assert profile.career.era == 3.2
    assert profile.games
    latest_regular = next(game for game in profile.games if game.date == "2026-09-19")
    assert latest_regular.so == 10
    assert latest_regular.ip == "7.0"


async def test_two_way_profile_includes_hitting_and_pitching(monkeypatch):
    _patch_stats(monkeypatch)
    profile = await get_player_profile("shohei-ohtani")
    assert profile.role == "two-way"
    assert profile.hitting is not None
    assert profile.pitching is not None
    assert profile.hitting.season is not None
    assert profile.hitting.season.hr == 45
    assert profile.pitching.season is not None
    assert profile.pitching.season.so == 100


async def test_full_season_games_include_postseason_not_spring(monkeypatch):
    _patch_stats(monkeypatch)
    profile = await get_player_profile("aaron-judge")
    dates = [game.date for game in profile.games]
    assert dates == [
        "2026-10-05",
        "2026-09-20",
        "2026-09-18",
        "2026-09-16",
        "2026-09-14",
        "2026-09-12",
        "2026-09-10",
    ]
    assert "2026-03-10" not in dates
    assert len(profile.games) > 5


async def test_l10_uses_last_ten_regular_season_games(monkeypatch):
    fake = FakeMlbStats()
    games = []
    for index in range(12):
        day = 20 - index
        games.append(
            _hitting_game(
                f"2026-09-{day:02d}",
                hits=1 if index < 10 else 4,
                at_bats=4,
                home_runs=0,
                rbi=0,
            )
        )
    games.append(_hitting_game("2026-10-05", game_type="D", hits=4, at_bats=4))
    fake.hitting_logs[JUDGE_ID] = games
    _patch_stats(monkeypatch, fake)
    profile = await get_player_profile("aaron-judge")
    assert profile.l10 is not None
    assert profile.l10.gp == 10
    # Newest ten regular games are 1-for-4 each: AVG .250. Older two are 4-for-4.
    assert profile.l10.avg == 0.25
    assert len(profile.games) == 13


async def test_recents_are_not_truncated_to_five(monkeypatch):
    _patch_stats(monkeypatch)
    profile = await get_player_profile("aaron-judge")
    assert len(profile.games) == 7
    pitcher = await get_player_profile("gerrit-cole")
    assert len(pitcher.games) == 7


async def test_game_log_failure_is_502(monkeypatch):
    fake = FakeMlbStats()

    async def fetch_stats(person_id: int, *, stats: str, group: str, season: int | None = None):
        if stats == "gameLog":
            raise MlbStatsRequestError("stats down")
        return await FakeMlbStats.fetch_stats(
            fake, person_id, stats=stats, group=group, season=season
        )

    _patch_stats(monkeypatch, fake)
    monkeypatch.setattr("app.domains.mlb.player_profile.fetch_player_stats", fetch_stats)
    try:
        await mlb_player_profile("aaron-judge", Response())
        raise AssertionError("expected 502")
    except HTTPException as exc:
        assert exc.status_code == 502


async def test_stats_api_down_and_unknown_is_502(monkeypatch):
    fake = FakeMlbStats()
    fake.fail_search = True
    _patch_stats(monkeypatch, fake)
    try:
        await mlb_player_profile("aaron-judge", Response())
        raise AssertionError("expected 502")
    except HTTPException as exc:
        assert exc.status_code == 502


async def test_profile_cache_header(monkeypatch):
    _patch_stats(monkeypatch)
    response = Response()
    profile = await mlb_player_profile("aaron-judge", response)
    assert profile.slug == "aaron-judge"
    assert response.headers["Cache-Control"] == "private, max-age=300"


async def test_headshot_uses_espn_when_index_has_player(monkeypatch):
    _patch_stats(monkeypatch)

    async def index():
        return {
            "aaron judge": {
                "espn_id": "33192",
                "position": "RF",
                "team_abbrev": "NYY",
                "headshot_url": "https://a.espncdn.com/i/headshots/mlb/players/full/33192.png",
            }
        }

    monkeypatch.setattr("app.domains.mlb.player_profile.get_mlb_player_index", index)
    profile = await get_player_profile("aaron-judge")
    assert profile.headshot_url == "https://a.espncdn.com/i/headshots/mlb/players/full/33192.png"
