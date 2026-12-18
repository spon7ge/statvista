"""Pinnacle tennis snapshots: match lines and player props only."""

from __future__ import annotations

from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_pinnacle as pin


def _match(mid: int, *, parent: int | None = None, units: str = "Sets", status: str = "pending") -> dict:
    return {
        "id": mid,
        "type": "matchup",
        "parentId": parent,
        "units": units,
        "status": status,
        "startTime": "2099-12-18T06:00:00Z",
        "isLive": False,
        "league": {"id": 1, "name": "ATP Challenger Nonthaburi - QF"},
        "participants": [
            {"alignment": "home", "name": "Ognjen Milic"},
            {"alignment": "away", "name": "Jie Cui"},
        ],
    }


def test_sport_id_is_tennis() -> None:
    assert pin.SPORT_ID == 33


def test_upcoming_matches_drop_games_children_started_and_futures() -> None:
    rows = [
        _match(10),
        _match(11, parent=10, units="Games"),
        _match(12, status="started"),
        {
            **_match(13),
            "league": {"id": 2, "name": "ATP French Open Winner"},
        },
    ]
    kept = pin.upcoming_matches(rows)
    assert [row["id"] for row in kept] == [10]


def test_game_url_uses_away_vs_home() -> None:
    url = pin.game_url(_match(1642324265))
    assert url == (
        "https://www.pinnacle.com/en/tennis/"
        "atp-challenger-nonthaburi-qf/jie-cui-vs-ognjen-milic/1642324265/"
    )
    assert pin.matchup_id_from_url(url) == "1642324265"


def test_team_markets_keep_full_match_lines_only() -> None:
    related = [
        _match(10),
        {
            **_match(11, parent=10, units="Games"),
            "participants": [
                {"alignment": "home", "name": "Ognjen Milic (Games)"},
                {"alignment": "away", "name": "Jie Cui (Games)"},
            ],
        },
    ]
    straight = [
        {
            "matchupId": 10,
            "type": "moneyline",
            "period": 0,
            "prices": [
                {"designation": "home", "price": -150},
                {"designation": "away", "price": 130},
            ],
        },
        {
            "matchupId": 10,
            "type": "moneyline",
            "period": 1,
            "prices": [
                {"designation": "home", "price": -120},
                {"designation": "away", "price": 100},
            ],
        },
        {
            "matchupId": 10,
            "type": "spread",
            "period": 0,
            "prices": [
                {"designation": "home", "points": -1.5, "price": -110},
                {"designation": "away", "points": 1.5, "price": -110},
            ],
        },
        {
            "matchupId": 10,
            "type": "total",
            "period": 0,
            "prices": [
                {"designation": "over", "points": 2.5, "price": -130},
                {"designation": "under", "points": 2.5, "price": 110},
            ],
        },
        {
            "matchupId": 11,
            "type": "spread",
            "period": 0,
            "prices": [
                {"designation": "home", "points": -3.5, "price": -105},
                {"designation": "away", "points": 3.5, "price": -115},
            ],
        },
        {
            "matchupId": 11,
            "type": "total",
            "period": 0,
            "prices": [
                {"designation": "over", "points": 22.5, "price": -110},
                {"designation": "under", "points": 22.5, "price": -110},
            ],
        },
    ]
    markets = pin.team_markets_from_arrays(straight, related, "10")
    assert set(markets) == {"moneyline", "spread", "total", "set_spread", "total_sets"}
    assert len(markets["moneyline"]) == 1
    assert markets["moneyline"][0]["period"] == 0
    assert markets["set_spread"][0]["lines"][0]["points"] == -1.5
    assert markets["total_sets"][0]["lines"][0]["points"] == 2.5
    assert markets["spread"][0]["lines"][0]["team"] == "Ognjen Milic"
    assert markets["total"][0]["lines"][0]["points"] == 22.5


def test_props_drop_set_by_set_and_futures() -> None:
    related = [
        {
            "id": 90,
            "type": "special",
            "units": "Aces",
            "parentId": 10,
            "periods": [{"period": 0}],
            "special": {"category": "Player Props", "description": "Jie Cui Total Aces"},
        },
        {
            "id": 91,
            "type": "special",
            "units": "Aces",
            "parentId": 10,
            "periods": [{"period": 1}],
            "special": {"category": "Player Props", "description": "Jie Cui 1st Set Aces"},
        },
        {
            "id": 92,
            "type": "special",
            "units": "Break Points",
            "parentId": 10,
            "periods": [{"period": 0}],
            "special": {"category": "Player Props", "description": "Ognjen Milic Total Break Points"},
        },
        {
            "id": 93,
            "type": "special",
            "units": "Winner",
            "periods": [{"period": 0}],
            "special": {"category": "Futures", "description": "Tournament Winner"},
        },
    ]
    straight = [
        {
            "matchupId": 90,
            "type": "total",
            "period": 0,
            "prices": [
                {"participantId": 1, "points": 6.5, "price": -120},
                {"participantId": 2, "points": 6.5, "price": 100},
            ],
        },
        {
            "matchupId": 91,
            "type": "total",
            "period": 0,
            "prices": [
                {"participantId": 1, "points": 3.5, "price": -110},
                {"participantId": 2, "points": 3.5, "price": -110},
            ],
        },
        {
            "matchupId": 92,
            "type": "total",
            "period": 0,
            "prices": [
                {"participantId": 1, "points": 4.5, "price": -115},
                {"participantId": 2, "points": 4.5, "price": -105},
            ],
        },
    ]
    props = pin.props_from_arrays(straight, related)
    assert [(row["player"], row["stat"], row["line"]) for row in props] == [
        ("Jie Cui", "aces", 6.5),
        ("Ognjen Milic", "break_points", 4.5),
    ]


def test_save_snapshots_writes_props_and_team(tmp_path) -> None:
    games = [
        {
            "matchup_id": 10,
            "label": "Jie Cui vs Ognjen Milic",
            "props": [{"stat": "aces", "player": "Jie Cui", "line": 6.5}],
            "team_markets": {"moneyline": [{"period": 0, "lines": []}]},
        }
    ]
    props_path, team_path = pin.save_snapshots(
        games, str(tmp_path / "props" / "pinnacle_tennis_props.json")
    )
    props = read_snapshot(props_path)
    team = read_snapshot(team_path)
    assert props["sport"] == "tennis"
    assert props["league"] == "tennis"
    assert props["games"][0]["props"][0]["stat"] == "aces"
    assert "team_markets" not in props["games"][0]
    assert team["games"][0]["team_markets"]["moneyline"][0]["period"] == 0
    assert "props" not in team["games"][0]
    assert team_path.endswith("_team.parquet")
