from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from app.domains.nfl.game_detail import normalize_espn_summary

FIXTURES = Path(__file__).parent / "fixtures"


def _payload() -> dict:
    return json.loads((FIXTURES / "espn_nfl_summary.json").read_text())


def _detail(payload: dict | None = None):
    return normalize_espn_summary(
        payload or _payload(),
        espn_event_id="401873139",
        fetched_at="2026-12-21T19:00:00-08:00",
    )


def test_normalize_live_summary_sets_teams_status_and_game_info() -> None:
    detail = _detail()

    assert detail.league == "nfl"
    assert detail.espn_event_id == "401873139"
    assert detail.status == "live"
    assert detail.status_label == "Q3 7:40"
    assert detail.away.abbrev == "NE"
    assert detail.home.abbrev == "KC"
    assert detail.away.score == 13
    assert detail.home.score == 14
    assert detail.away.record == "7-6"
    assert detail.home.record == "9-4"
    assert detail.away.color == "#002a5c"
    assert detail.home.color == "#e31837"
    assert detail.venue == "Arrowhead Stadium"
    assert detail.venue_city == "Kansas City"
    assert detail.venue_state == "MO"
    assert detail.broadcast == "ESPN / ABC"
    assert detail.game_date == "2026-12-22"
    assert detail.officials
    assert detail.officials[0].name == "Shawn Smith"
    assert detail.officials[0].position == "Referee"


def test_normalize_live_summary_maps_situation_from_latest_play() -> None:
    detail = _detail()

    assert detail.situation is not None
    assert detail.situation.possession_team_id == "12"
    assert detail.situation.down == 2
    assert detail.situation.distance == 7
    assert detail.situation.yards_to_endzone == 13
    assert detail.situation.down_distance_text == "2nd & 7 at NE 13"
    assert "K.Walker up the middle to NE 13" in (detail.situation.last_play_text or "")
    assert detail.last_play_text
    assert "K.Walker up the middle to NE 13" in detail.last_play_text


def test_normalize_kickoff_hides_situation_but_keeps_last_play_text() -> None:
    payload = _payload()
    last = payload["drives"]["current"]["plays"][-1]
    last["type"] = {"id": "53", "text": "Kickoff", "abbreviation": "K"}

    detail = _detail(payload)

    assert detail.situation is None
    assert detail.last_play_text


def test_normalize_missing_drives_yields_null_situation() -> None:
    payload = _payload()
    payload["drives"] = {}

    detail = _detail(payload)

    assert detail.situation is None
    assert detail.last_play_text is None
    assert detail.drives == []
    assert detail.scoring_plays


def test_normalize_maps_scoring_plays_drives_and_line_score() -> None:
    detail = _detail()

    assert detail.line_score is not None
    assert detail.line_score.away == [7, 6, 0]
    assert detail.line_score.home == [7, 7, 0]
    assert detail.scoring_plays[0].text.startswith("Eli Raridon 49 Yd pass")
    assert detail.scoring_plays[-1].away_score == 13
    assert detail.scoring_plays[-1].home_score == 14
    assert detail.drives[-1].is_current is True
    assert detail.drives[-1].result == "In progress"
    assert detail.drives[0].result == "Punt"
    assert detail.drives[0].description


def test_normalize_maps_box_score_team_stats_and_win_probability() -> None:
    detail = _detail()

    assert detail.box_score is not None
    passing = next(group for group in detail.box_score.away if group.name == "passing")
    assert passing.columns == ["C/ATT", "YDS", "AVG", "TD", "INT", "SACKS", "RTG"]
    assert passing.athletes[0].name == "Tommy DeVito"
    assert passing.athletes[0].stats[1] == "130"
    rushing = next(group for group in detail.box_score.home if group.name == "rushing")
    assert rushing.athletes[0].name == "Kenneth Walker III"
    labels = [row.label for row in detail.team_stats]
    assert labels == [
        "Total yards",
        "Passing yards",
        "Rushing yards",
        "First downs",
        "3rd down",
        "Turnovers",
        "Penalties",
        "Time of poss.",
    ]
    by_label = {row.label: row for row in detail.team_stats}
    assert by_label["Total yards"].away_value == "199"
    assert by_label["Total yards"].home_value == "195"
    assert by_label["Passing yards"].away_value == "119"
    assert by_label["Rushing yards"].home_value == "129"
    assert by_label["First downs"].away_value == "10"
    assert by_label["3rd down"].away_value == "6/10"
    assert by_label["3rd down"].home_value == "2/6"
    assert by_label["Penalties"].away_value == "5–30"
    assert by_label["Penalties"].home_value == "1–10"
    assert by_label["Time of poss."].away_value == "17:47"
    assert detail.win_probability is not None
    assert detail.win_probability.timeline
    assert detail.win_probability.home_win_pct == detail.win_probability.timeline[-1].home_win_pct


def test_normalize_scheduled_game_leader_includes_full_name() -> None:
    payload = json.loads((FIXTURES / "espn_nfl_summary_scheduled.json").read_text())
    detail = normalize_espn_summary(
        payload,
        espn_event_id="401873140",
        fetched_at="2026-12-22T13:00:00-08:00",
    )

    assert detail.game_leaders is not None
    passing = detail.game_leaders.leaders[0]
    assert passing.last_name == "Stroud"
    assert passing.name == "C.J. Stroud"
