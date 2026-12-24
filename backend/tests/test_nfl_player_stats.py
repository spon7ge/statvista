from app.domains.nfl.passer_rating import passer_rating
from app.domains.nfl.player_stats import game_line, played, position_group, season_line
from app.domains.nfl.team_preview import _passer_rating


def test_position_group_table() -> None:
    assert position_group("QB") == "qb"
    assert position_group("WR") == "wr"
    assert position_group("CB") == "def"
    assert position_group("K") == "k"
    assert position_group("P") == "p"


def test_position_group_covers_remaining_groups() -> None:
    assert position_group("RB") == "rb"
    assert position_group("FB") == "rb"
    assert position_group("TE") == "te"
    assert position_group("LB") == "def"
    assert position_group("DE") == "def"
    assert position_group("SAF") == "def"
    assert position_group("KR") == "ret"
    assert position_group("PR") == "ret"
    assert position_group("OT") == "other"
    assert position_group("C") == "other"
    assert position_group("LS") == "other"
    assert position_group(None) == "other"
    assert position_group("qb") == "qb"


def test_played_includes_punts() -> None:
    assert played({"attempts": 0, "punt_attempts": 4}) is True
    assert played({"attempts": 0, "carries": 0, "targets": 0}) is False


def test_played_reads_nflverse_punt_attempts_and_other_counting_fields() -> None:
    assert played({"pt_att": 3}) is True
    assert played({"carries": 1}) is True
    assert played({"targets": 1}) is True
    assert played({"def_tackles_solo": 1}) is True
    assert played({"def_tackle_assists": 1}) is True
    assert played({"def_sacks": 0.5}) is True
    assert played({"fg_att": 1}) is True
    assert played({"pat_att": 1}) is True
    assert played({"punt_returns": 1}) is True
    assert played({"kickoff_returns": 1}) is True
    assert played({}) is False


def test_qb_season_line_adds_rushing_only_when_attempts_exist() -> None:
    pocket = season_line("qb", [{"attempts": 30, "completions": 20, "passing_yards": 250, "passing_tds": 2, "passing_interceptions": 0, "carries": 0, "rushing_yards": 0, "rushing_tds": 0}], "2026")
    dual = season_line("qb", [{"attempts": 30, "completions": 20, "passing_yards": 250, "passing_tds": 2, "passing_interceptions": 0, "carries": 6, "rushing_yards": 40, "rushing_tds": 1}], "2026")
    assert pocket["rush_att"] is None
    assert dual["rush_att"] == 6
    assert dual["pass_yds"] == 250


def test_qb_season_line_sums_games_and_reuses_team_preview_rating() -> None:
    rows = [
        {"attempts": 30, "completions": 20, "passing_yards": 250, "passing_tds": 2, "passing_interceptions": 0, "carries": 0, "rushing_yards": 0, "rushing_tds": 0},
        {"attempts": 20, "completions": 10, "passing_yards": 100, "passing_tds": 1, "passing_interceptions": 1, "carries": 0, "rushing_yards": 0, "rushing_tds": 0},
    ]
    line = season_line("qb", rows, "2026")
    assert line is not None
    assert line["label"] == "2026"
    assert line["gp"] == 2
    assert line["cmp"] == 30
    assert line["att"] == 50
    assert line["cmp_pct"] == 60.0
    assert line["pass_yds"] == 350
    assert line["pass_td"] == 3
    assert line["ints"] == 1
    expected = passer_rating(30, 50, 350, 3, 1)
    assert expected is not None
    assert isinstance(expected, float)
    assert line["rtg"] == round(expected, 1)
    assert _passer_rating(30, 50, 350, 3, 1) == f"{line['rtg']:.1f}"
    assert line["rush_att"] is None
    assert line["rush_yds"] is None
    assert line["rush_td"] is None


def test_qb_game_line_keeps_counting_stats_whole() -> None:
    line = game_line(
        "qb",
        {
            "attempts": 30,
            "completions": 20,
            "passing_yards": 250,
            "passing_tds": 2,
            "passing_interceptions": 0,
            "carries": 6,
            "rushing_yards": 40,
            "rushing_tds": 1,
        },
    )
    assert line["cmp"] == 20
    assert line["att"] == 30
    assert line["cmp_pct"] == 66.7
    assert line["pass_yds"] == 250
    assert line["rush_att"] == 6
    assert line["rush_yds"] == 40
    assert line["rush_td"] == 1


def test_rb_season_line_uses_yards_per_carry_and_receiving_when_targeted() -> None:
    plain = season_line(
        "rb",
        [{"carries": 20, "rushing_yards": 80, "rushing_tds": 1, "targets": 0, "receptions": 0, "receiving_yards": 0, "receiving_tds": 0}],
        "2026",
    )
    dual = season_line(
        "rb",
        [
            {"carries": 10, "rushing_yards": 40, "rushing_tds": 0, "targets": 3, "receptions": 2, "receiving_yards": 18, "receiving_tds": 0},
            {"carries": 10, "rushing_yards": 40, "rushing_tds": 1, "targets": 2, "receptions": 2, "receiving_yards": 22, "receiving_tds": 1},
        ],
        "2026",
    )
    assert plain is not None
    assert plain["rush_att"] == 20
    assert plain["rush_yds"] == 80
    assert plain["avg"] == 4.0
    assert plain["rush_td"] == 1
    assert plain["rec"] is None
    assert plain["rec_yds"] is None
    assert plain["rec_td"] is None
    assert dual is not None
    assert dual["gp"] == 2
    assert dual["avg"] == 4.0
    assert dual["rec"] == 4
    assert dual["rec_yds"] == 40
    assert dual["rec_td"] == 1


def test_wr_season_line_adds_rushing_only_when_carries_exist() -> None:
    plain = season_line(
        "wr",
        [{"receptions": 8, "targets": 10, "receiving_yards": 100, "receiving_tds": 1, "carries": 0, "rushing_yards": 0}],
        "2026",
    )
    rusher = season_line(
        "te",
        [{"receptions": 4, "targets": 6, "receiving_yards": 50, "receiving_tds": 0, "carries": 2, "rushing_yards": 12}],
        "2026",
    )
    assert plain is not None
    assert plain["rec"] == 8
    assert plain["tgt"] == 10
    assert plain["rec_yds"] == 100
    assert plain["avg"] == 12.5
    assert plain["rec_td"] == 1
    assert plain["rush_att"] is None
    assert plain["rush_yds"] is None
    assert rusher is not None
    assert rusher["avg"] == 12.5
    assert rusher["rush_att"] == 2
    assert rusher["rush_yds"] == 12


def test_defense_season_line_combines_tackles() -> None:
    line = season_line(
        "def",
        [
            {"def_tackles_solo": 4, "def_tackle_assists": 2, "def_sacks": 0.5, "def_tackles_for_loss": 1, "def_pass_defended": 1, "def_interceptions": 0},
            {"def_tackles_solo": 3, "def_tackle_assists": 1, "def_sacks": 1.0, "def_tackles_for_loss": 2, "def_pass_defended": 0, "def_interceptions": 1},
        ],
        "2026",
    )
    assert line is not None
    assert line["tkl"] == 7
    assert line["ast"] == 3
    assert line["comb"] == 10
    assert line["sack"] == 1.5
    assert line["tfl"] == 3
    assert line["pd"] == 1
    assert line["ints"] == 1


def test_kicker_season_line_computes_pct_points_and_long() -> None:
    line = season_line(
        "k",
        [
            {"fg_made": 2, "fg_att": 3, "fg_long": 43, "pat_made": 2, "pat_att": 2},
            {"fg_made": 1, "fg_att": 1, "fg_long": 51, "pat_made": 3, "pat_att": 3},
        ],
        "2026",
    )
    assert line is not None
    assert line["fgm"] == 3
    assert line["fga"] == 4
    assert line["fg_pct"] == 75.0
    assert line["lng"] == 51
    assert line["xpm"] == 5
    assert line["xpa"] == 5
    assert line["pts"] == 14


def test_punter_season_line_uses_nflverse_punt_fields() -> None:
    line = season_line(
        "p",
        [
            {"pt_att": 4, "pt_yards": 180, "pt_long": 52},
            {"pt_att": 2, "pt_yards": 100, "pt_long": 61},
        ],
        "2026",
    )
    assert line is not None
    assert line["gp"] == 2
    assert line["punts"] == 6
    assert line["punt_yds"] == 280
    assert line["avg"] == 46.7
    assert line["lng"] == 61


def test_returner_season_line_adds_punt_and_kick_returns() -> None:
    line = season_line(
        "ret",
        [
            {"punt_returns": 2, "punt_return_yards": 24, "kickoff_returns": 1, "kickoff_return_yards": 28, "special_teams_tds": 0},
            {"punt_returns": 1, "punt_return_yards": 40, "kickoff_returns": 0, "kickoff_return_yards": 0, "special_teams_tds": 1},
        ],
        "2026",
    )
    assert line is not None
    assert line["ret"] == 4
    assert line["ret_yds"] == 92
    assert line["ret_td"] == 1


def test_season_line_uses_player_reg_games_and_returns_none_without_counting_stats() -> None:
    qb = season_line(
        "qb",
        [{"games": 13, "attempts": 478, "completions": 305, "passing_yards": 3494, "passing_tds": 26, "passing_interceptions": 6, "carries": 38, "rushing_yards": 188, "rushing_tds": 1}],
        "2026",
    )
    assert qb is not None
    assert qb["gp"] == 13
    assert qb["att"] == 478
    assert season_line("qb", [], "2026") is None
    assert season_line("other", [{"games": 16}], "2026") is None


def test_other_game_line_is_gp_only() -> None:
    assert game_line("other", {"attempts": 0}) == {"gp": 1}


def test_shared_passer_rating_returns_unformatted_number() -> None:
    rating = passer_rating(305, 478, 3494, 26, 6)
    assert isinstance(rating, float)
    assert f"{rating:.1f}" == "98.6"
    assert passer_rating(20, 0, 0, 0, 0) is None
    assert _passer_rating(305, 478, 3494, 26, 6) == "98.6"
