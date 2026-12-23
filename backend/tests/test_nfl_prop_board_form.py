"""L5 / L10 / L15 / H2H from cached NFL player-week rows."""

import polars as pl

from app.domains.nfl import prop_board_form as form
from app.domains.nfl.prop_board_form import h2h_rate, hit_rates, l10_snapshot, load_hit_context


def _game(week: int, yards: int, opponent: str, season: int = 2026) -> dict:
    return {
        "season": season,
        "week": week,
        "opponent": opponent,
        "date": f"{season}-12-{week:02d}",
        "home_away": "home",
        "played": True,
        "stats": {"passing_yards": yards, "rushing_yards": 10, "receiving_yards": yards},
    }


def test_hit_rates_use_the_newest_games_not_the_oldest():
    games = [_game(week, 30 if week >= 10 else 10, "KC") for week in range(5, 15)]

    l5, l10, l15 = hit_rates("passing_yards", "over", 25.5, games)

    assert (l5, l10, l15) == (100, 50, 50)


def test_a_push_is_not_a_hit_for_either_side():
    games = [_game(14, 25, "KC")]

    assert hit_rates("passing_yards", "over", 25.5, games)[0] == 0
    assert hit_rates("passing_yards", "under", 25.5, games)[0] == 100
    assert hit_rates("passing_yards", "over", 25, games)[0] == 0
    assert hit_rates("passing_yards", "under", 25, games)[0] == 0


def test_combo_stats_add_the_two_columns():
    games = [_game(14, 20, "KC")]

    assert hit_rates("rushing_receiving_yards", "over", 25.5, games)[0] == 100


def test_an_unmapped_stat_has_no_rate():
    assert hit_rates("longest_completion", "over", 20.5, [_game(14, 40, "KC")]) == (
        None,
        None,
        None,
    )


def test_a_week_the_player_did_not_play_is_skipped():
    sat_out = _game(14, 0, "KC")
    sat_out["played"] = False
    played = [_game(week, 10, "KC") for week in range(9, 14)]

    l5, _, _ = hit_rates("passing_yards", "over", 25.5, [sat_out, *played])

    assert l5 == 0


def test_h2h_counts_this_season_and_last_against_that_opponent_only():
    games = [
        _game(14, 30, "KC"),
        _game(12, 30, "KC"),
        _game(8, 10, "KC"),
        _game(11, 40, "LAC"),
        _game(18, 30, "KC", season=2025),
    ]

    assert h2h_rate("passing_yards", "over", 25.5, games, "kc") == 75
    assert h2h_rate("passing_yards", "over", 25.5, games, None) is None
    assert h2h_rate("passing_yards", "over", 25.5, games, "BUF") is None


def test_load_indexes_the_player_and_the_next_unplayed_opponent(monkeypatch):
    week = pl.DataFrame(
        {
            "player_id": ["00-1", "00-1"],
            "player_display_name": ["Bo Nix", "Bo Nix"],
            "headshot_url": ["https://example/nix.png", "https://example/nix.png"],
            "season": [2026, 2026],
            "week": [13, 14],
            "season_type": ["REG", "REG"],
            "game_id": ["2026_13_KC_DEN", "2026_14_DEN_NYJ"],
            "team": ["DEN", "DEN"],
            "opponent_team": ["KC", "NYJ"],
            "attempts": [30, 30],
            "passing_yards": [200, 280],
            "def_tackles_solo": [0, 0],
            "gameday": ["2026-12-06", "2026-12-13"],
        }
    )
    previous = week.clear()
    schedules = pl.DataFrame(
        {
            "game_id": ["2026_14_DEN_NYJ", "2026_15_DEN_LAC"],
            "gameday": ["2026-12-13", "2026-12-19"],
            "home_team": ["NYJ", "LAC"],
            "away_team": ["DEN", "DEN"],
            "home_score": [20, None],
        }
    )

    def read(name: str, *, previous: bool = False):
        if name == "schedules":
            return schedules
        if previous:
            return previous
        return week

    monkeypatch.setattr(form, "load_nfl_table", read)
    monkeypatch.setattr(form, "_today", lambda: "2026-12-18")

    context = load_hit_context()

    assert context.unavailable is False
    assert context.profiles["bo nix"].opponent == "LAC"
    assert context.profiles["bo nix"].home_away == "away"
    assert context.profiles["bo nix"].headshot_url == "https://example/nix.png"
    assert context.profiles["bo nix"].game_id == "2026_15_DEN_LAC"
    assert [game["week"] for game in context.current["bo nix"]] == [14, 13]
    assert context.current["bo nix"][0]["date"] == "2026-12-13"


def test_next_game_prefers_the_espn_id_when_the_schedule_has_one(monkeypatch):
    week = pl.DataFrame(
        {
            "player_id": ["00-1"],
            "player_display_name": ["Bo Nix"],
            "headshot_url": ["https://example/nix.png"],
            "season": [2026],
            "week": [14],
            "season_type": ["REG"],
            "game_id": ["2026_14_DEN_NYJ"],
            "team": ["DEN"],
            "opponent_team": ["NYJ"],
            "attempts": [30],
            "passing_yards": [280],
            "def_tackles_solo": [0],
            "gameday": ["2026-12-13"],
        }
    )
    previous = week.clear()
    schedules = pl.DataFrame(
        {
            "game_id": ["2026_15_DEN_LAC"],
            "espn": ["401873140"],
            "gameday": ["2026-12-19"],
            "home_team": ["LAC"],
            "away_team": ["DEN"],
            "home_score": [None],
        }
    )

    def read(name: str, *, previous: bool = False):
        if name == "schedules":
            return schedules
        if previous:
            return previous
        return week

    monkeypatch.setattr(form, "load_nfl_table", read)
    monkeypatch.setattr(form, "_today", lambda: "2026-12-18")

    context = load_hit_context()

    assert context.profiles["bo nix"].game_id == "401873140"


def test_next_game_skips_a_past_schedule_row_with_no_score(monkeypatch):
    week = pl.DataFrame(
        {
            "player_id": ["00-1"],
            "player_display_name": ["C.J. Stroud"],
            "headshot_url": ["https://example/stroud.png"],
            "season": [2026],
            "week": [15],
            "season_type": ["REG"],
            "game_id": ["2026_15_JAX_HOU"],
            "team": ["HOU"],
            "opponent_team": ["JAX"],
            "attempts": [30],
            "passing_yards": [280],
            "def_tackles_solo": [0],
            "gameday": ["2026-12-20"],
        }
    )
    previous = week.clear()
    schedules = pl.DataFrame(
        {
            "game_id": ["2026_15_JAX_HOU", "2026_16_HOU_PHI"],
            "espn": ["401873132", "401873140"],
            "gameday": ["2026-12-20", "2026-12-24"],
            "home_team": ["HOU", "PHI"],
            "away_team": ["JAX", "HOU"],
            "home_score": [None, None],
        }
    )

    def read(name: str, *, previous: bool = False):
        if name == "schedules":
            return schedules
        if previous:
            return previous
        return week

    monkeypatch.setattr(form, "load_nfl_table", read)
    monkeypatch.setattr(form, "_today", lambda: "2026-12-22")

    context = load_hit_context()

    assert context.profiles["c.j. stroud"].opponent == "PHI"
    assert context.profiles["c.j. stroud"].home_away == "away"
    assert context.profiles["c.j. stroud"].game_id == "401873140"


def test_l10_snapshot_is_the_newest_ten_values():
    games = [_game(week, week, "KC") for week in range(1, 16)]

    snapshot = l10_snapshot("passing_yards", "over", 10.5, games)

    assert snapshot["hits"] == {"hits": 5, "n": 10}
    assert [game["value"] for game in snapshot["games"]] == list(range(15, 5, -1))
