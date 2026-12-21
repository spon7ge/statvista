from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.domains.nfl.schemas_scoreboard import NflGame, NflTeam
from app.domains.nfl.scoreboard import (
    combine_with_overnight_carryover,
    format_kickoff_label,
    normalize_espn_scoreboard,
    slate_et_date,
)

ET = ZoneInfo("America/New_York")
FIXTURES = Path(__file__).parent / "fixtures"


def test_normalize_espn_sets_league_venue_records_logos_and_live_label():
    payload = json.loads((FIXTURES / "espn_nfl_scoreboard.json").read_text())
    g = normalize_espn_scoreboard(payload, date_et="2026-12-20")[0]
    assert g.league == "nfl"
    assert g.espn_event_id == "401772001"
    assert g.id == "espn-401772001"
    assert g.status == "live"
    assert g.status_label == "Q2 8:21"
    assert g.venue == "Highmark Stadium"
    assert g.venue_city == "Orchard Park"
    assert g.away.abbrev == "CHI"
    assert g.away.record == "9-5"
    assert g.home.abbrev == "BUF"
    assert g.home.logo_url.endswith("/buf.png")
    assert g.away.score == 14
    assert g.home.score == 17


def test_normalize_espn_hides_scheduled_scores_and_uses_kickoff_label():
    payload = {
        "events": [
            {
                "id": "2",
                "date": "2026-12-25T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "0",
                                "team": {
                                    "abbreviation": "DEN",
                                    "displayName": "Denver Broncos",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "0",
                                "team": {
                                    "abbreviation": "BUF",
                                    "displayName": "Buffalo Bills",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "pre",
                        "completed": False,
                        "name": "STATUS_SCHEDULED",
                    }
                },
            }
        ]
    }
    g = normalize_espn_scoreboard(payload, date_et="2026-12-25")[0]
    assert g.status == "scheduled"
    assert g.status_label == "1:00 PM ET"
    assert g.away.score is None
    assert g.home.score is None


def test_normalize_espn_final_ot_and_postponed():
    final_ot = {
        "events": [
            {
                "id": "3",
                "date": "2026-12-20T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "27",
                                "team": {
                                    "abbreviation": "PHI",
                                    "displayName": "Philadelphia Eagles",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "24",
                                "team": {
                                    "abbreviation": "SEA",
                                    "displayName": "Seattle Seahawks",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "post",
                        "completed": True,
                        "name": "STATUS_FINAL",
                        "shortDetail": "Final/OT",
                    }
                },
            }
        ]
    }
    g = normalize_espn_scoreboard(final_ot, date_et="2026-12-20")[0]
    assert g.status == "final"
    assert g.status_label == "Final/OT"

    postponed = {
        "events": [
            {
                "id": "4",
                "date": "2026-12-20T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "0",
                                "team": {
                                    "abbreviation": "NYG",
                                    "displayName": "New York Giants",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "0",
                                "team": {
                                    "abbreviation": "DAL",
                                    "displayName": "Dallas Cowboys",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "post",
                        "completed": False,
                        "name": "STATUS_POSTPONED",
                        "shortDetail": "Postponed",
                    }
                },
            }
        ]
    }
    p = normalize_espn_scoreboard(postponed, date_et="2026-12-20")[0]
    assert p.status == "scheduled"
    assert p.status_label == "Postponed"
    assert p.away.score is None


def test_combine_with_overnight_carryover_keeps_live_yesterday():
    today = [
        NflGame(
            id="espn-2",
            espn_event_id="2",
            status="scheduled",
            status_label="1:00 PM ET",
            away=NflTeam(abbrev="NYJ", name="New York Jets"),
            home=NflTeam(abbrev="MIA", name="Miami Dolphins"),
            start_time_et="2026-12-21T18:00:00Z",
        )
    ]
    yesterday = [
        NflGame(
            id="espn-1",
            espn_event_id="1",
            status="live",
            status_label="Q4 1:12",
            away=NflTeam(abbrev="LAR", name="Los Angeles Rams", score=20),
            home=NflTeam(abbrev="SEA", name="Seattle Seahawks", score=17),
            start_time_et="2026-12-21T01:20:00Z",
        )
    ]
    merged = combine_with_overnight_carryover(today, yesterday)
    assert [g.espn_event_id for g in merged] == ["1", "2"]


def test_slate_et_date_lags_until_3am():
    assert slate_et_date(now=datetime(2026, 12, 21, 2, 30, tzinfo=ET)) == "2026-12-20"
    assert slate_et_date(now=datetime(2026, 12, 21, 3, 0, tzinfo=ET)) == "2026-12-21"


def test_format_kickoff_label():
    assert format_kickoff_label("2026-12-20T18:00:00Z") == "1:00 PM ET"


def test_normalize_espn_tbd_kickoff_when_time_invalid():
    payload = {
        "events": [
            {
                "id": "5",
                "date": "2027-01-10T05:00Z",
                "competitions": [
                    {
                        "timeValid": False,
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "0",
                                "team": {
                                    "abbreviation": "KC",
                                    "displayName": "Kansas City Chiefs",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "0",
                                "team": {
                                    "abbreviation": "BUF",
                                    "displayName": "Buffalo Bills",
                                },
                            },
                        ],
                    }
                ],
                "status": {
                    "type": {
                        "state": "pre",
                        "completed": False,
                        "name": "STATUS_SCHEDULED",
                        "shortDetail": "TBD",
                    }
                },
            }
        ]
    }
    g = normalize_espn_scoreboard(payload, date_et="2027-01-10")[0]
    assert g.status == "scheduled"
    assert g.status_label == "TBD"
    assert g.away.score is None
    assert g.home.score is None


def test_normalize_espn_live_overtime_label():
    payload = {
        "events": [
            {
                "id": "6",
                "date": "2026-12-20T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "24",
                                "team": {
                                    "abbreviation": "PHI",
                                    "displayName": "Philadelphia Eagles",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "24",
                                "team": {
                                    "abbreviation": "SEA",
                                    "displayName": "Seattle Seahawks",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "in",
                        "completed": False,
                        "name": "STATUS_IN_PROGRESS",
                        "shortDetail": "8:21 - OT",
                    },
                    "period": 5,
                    "displayClock": "8:21",
                },
            }
        ]
    }
    g = normalize_espn_scoreboard(payload, date_et="2026-12-20")[0]
    assert g.status == "live"
    assert g.status_label == "OT 8:21"


def test_normalize_espn_plain_final_and_halftime_labels():
    final = {
        "events": [
            {
                "id": "7",
                "date": "2026-12-20T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "23",
                                "team": {
                                    "abbreviation": "PHI",
                                    "displayName": "Philadelphia Eagles",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "20",
                                "team": {
                                    "abbreviation": "SEA",
                                    "displayName": "Seattle Seahawks",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "post",
                        "completed": True,
                        "name": "STATUS_FINAL",
                        "shortDetail": "Final",
                    }
                },
            }
        ]
    }
    g = normalize_espn_scoreboard(final, date_et="2026-12-20")[0]
    assert g.status == "final"
    assert g.status_label == "Final"

    halftime = {
        "events": [
            {
                "id": "8",
                "date": "2026-12-20T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "10",
                                "team": {
                                    "abbreviation": "BUF",
                                    "displayName": "Buffalo Bills",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "7",
                                "team": {
                                    "abbreviation": "CHI",
                                    "displayName": "Chicago Bears",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "in",
                        "completed": False,
                        "name": "STATUS_HALFTIME",
                        "shortDetail": "Halftime",
                    },
                    "period": 2,
                    "displayClock": "0:00",
                },
            }
        ]
    }
    h = normalize_espn_scoreboard(halftime, date_et="2026-12-20")[0]
    assert h.status == "halftime"
    assert h.status_label == "Halftime"
