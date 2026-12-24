from app.domains.nfl.player_splits import season_splits
from app.domains.nfl.player_stats import season_line


def _qb_row(**overrides: object) -> dict:
    row = {
        "season_type": "REG",
        "week": 1,
        "game_id": "2026_01_HOU_PHI",
        "team": "HOU",
        "opponent_team": "PHI",
        "home_away": "away",
        "passing_yards": 250,
        "attempts": 30,
        "completions": 20,
        "passing_tds": 2,
        "passing_interceptions": 0,
        "date": "2026-09-13",
    }
    row.update(overrides)
    return row


def test_splits_cover_location_result_month_conference_division_opponent() -> None:
    rows = [
        {"season_type": "REG", "week": 1, "game_id": "2026_01_HOU_PHI", "team": "HOU", "opponent_team": "PHI", "home_away": "away", "passing_yards": 250, "attempts": 30, "completions": 20, "passing_tds": 2, "passing_interceptions": 0, "date": "2026-09-13"},
        {"season_type": "REG", "week": 2, "game_id": "2026_02_HOU_IND", "team": "HOU", "opponent_team": "IND", "home_away": "home", "passing_yards": 300, "attempts": 32, "completions": 22, "passing_tds": 3, "passing_interceptions": 1, "date": "2026-09-20"},
    ]
    scores = {
        "2026_01_HOU_PHI": {"home_team": "PHI", "away_team": "HOU", "home_score": 20, "away_score": 17},
        "2026_02_HOU_IND": {"home_team": "HOU", "away_team": "IND", "home_score": 27, "away_score": 24},
    }
    groups = {group["title"]: group for group in season_splits("qb", rows, "2026", scores)}
    assert [row["label"] for row in groups["Location"]["rows"]] == ["Home", "Road"]
    location = {row["label"]: row for row in groups["Location"]["rows"]}
    assert location["Home"]["pass_yds"] == 300
    assert location["Road"]["pass_yds"] == 250
    assert [row["label"] for row in groups["Result"]["rows"]] == ["Wins", "Losses"]
    result = {row["label"]: row for row in groups["Result"]["rows"]}
    assert result["Wins"]["gp"] == 1
    assert result["Wins"]["pass_yds"] == 300
    assert result["Losses"]["gp"] == 1
    assert result["Losses"]["pass_yds"] == 250
    assert "September" in [row["label"] for row in groups["Month"]["rows"]]
    assert "AFC" in [row["label"] for row in groups["Conference"]["rows"]]
    assert "AFC South" in [row["label"] for row in groups["Division"]["rows"]]
    assert {row["label"] for row in groups["Opponent"]["rows"]} == {"IND", "PHI"}


def test_splits_use_regular_season_only_and_keep_group_order() -> None:
    rows = [
        _qb_row(),
        _qb_row(
            season_type="POST",
            week=19,
            game_id="2026_19_HOU_KC",
            opponent_team="KC",
            home_away="home",
            date="2027-01-16",
        ),
    ]
    scores = {
        "2026_01_HOU_PHI": {"home_team": "PHI", "away_team": "HOU", "home_score": 20, "away_score": 17},
        "2026_19_HOU_KC": {"home_team": "HOU", "away_team": "KC", "home_score": 30, "away_score": 10},
    }
    groups = season_splits("qb", rows, "2026", scores)
    assert [group["title"] for group in groups] == [
        "Overall",
        "Location",
        "Result",
        "Month",
        "Conference",
        "Division",
        "Opponent",
    ]
    overall = groups[0]["rows"][0]
    expected = season_line("qb", [rows[0]], "2026")
    assert expected is not None
    assert overall["label"] == "2026"
    assert overall["gp"] == 1
    assert overall["pass_yds"] == expected["pass_yds"]
    assert {row["label"] for row in groups[-1]["rows"]} == {"PHI"}


def test_result_omitted_when_scores_empty() -> None:
    groups = {group["title"]: group for group in season_splits("qb", [_qb_row()], "2026", {})}
    assert "Result" not in groups
    assert "Overall" in groups
    assert "Location" in groups


def test_empty_location_bucket_is_omitted() -> None:
    groups = {group["title"]: group for group in season_splits("qb", [_qb_row()], "2026", {})}
    assert [row["label"] for row in groups["Location"]["rows"]] == ["Road"]


def test_opponent_and_division_canonicalize_aliases() -> None:
    rows = [
        _qb_row(team="JAC", opponent_team="WAS", game_id="2026_01_JAC_WAS", home_away="away"),
        _qb_row(
            week=2,
            team="JAC",
            opponent_team="LA",
            game_id="2026_02_LA_JAC",
            home_away="home",
            date="2026-09-20",
        ),
    ]
    groups = {group["title"]: group for group in season_splits("qb", rows, "2026", {})}
    assert {row["label"] for row in groups["Opponent"]["rows"]} == {"WSH", "LAR"}
    assert {row["label"] for row in groups["Division"]["rows"]} == {"NFC East", "NFC West"}
    assert {row["label"] for row in groups["Conference"]["rows"]} == {"NFC"}


def test_home_away_falls_back_to_game_id_sides() -> None:
    row = _qb_row()
    del row["home_away"]
    groups = {group["title"]: group for group in season_splits("qb", [row], "2026", {})}
    assert [item["label"] for item in groups["Location"]["rows"]] == ["Road"]


def test_no_regular_season_rows_returns_empty() -> None:
    assert season_splits("qb", [_qb_row(season_type="POST")], "2026", {}) == []

