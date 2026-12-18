"""DraftKings and FanDuel tennis line filters."""

from __future__ import annotations

from src.scrapers.nba.nba_draftking import Event as DkEvent
from src.scrapers.nba.nba_draftking import GameLine as DkGameLine
from src.scrapers.nba.nba_fanduel import Event as FdEvent
from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_draftking as dk
from src.scrapers.tennis import tennis_fanduel as fd


def test_draftkings_leagues_drop_futures() -> None:
    html = """
    {"displayGroupId":6,"eventGroupId":213785,"eventGroupName":"Challenger - Nonthaburi-4","nameIdentifier":"challenger-nonthaburi-4"}
    {"displayGroupId":6,"eventGroupId":99,"eventGroupName":"Wimbledon Men","nameIdentifier":"wimbledon-men"}
    {"displayGroupId":6,"eventGroupId":100,"eventGroupName":"Grand Slam Specials","nameIdentifier":"grand-slam-specials"}
    {"displayGroupId":4,"eventGroupId":42648,"eventGroupName":"NBA","nameIdentifier":"nba"}
    """
    leagues = dk.discover_leagues(html)
    assert [league.group_id for league in leagues] == ["213785"]


def test_draftkings_tabs_keep_match_lines_and_full_match_props() -> None:
    nav = {
        "title": "Nav Root",
        "children": [
            {
                "title": "Match Lines",
                "children": [
                    {"title": "Moneyline", "parameters": {"subcategoryId": "6364"}},
                    {"title": "Total Games", "parameters": {"subcategoryId": "16090"}},
                    {"title": "Games Spread", "parameters": {"subcategoryId": "16089"}},
                ],
            },
            {
                "title": "Sets",
                "children": [
                    {"title": "Set Spread", "parameters": {"subcategoryId": "11127"}},
                    {"title": "Moneyline - Listed Set", "parameters": {"subcategoryId": "6360"}},
                    {"title": "Correct Score - 1st Set", "parameters": {"subcategoryId": "16854"}},
                ],
            },
            {
                "title": "Player Props",
                "children": [
                    {"title": "Aces", "parameters": {"subcategoryId": "42"}},
                    {"title": "1st Set Aces", "parameters": {"subcategoryId": "43"}},
                ],
            },
        ],
    }
    tabs = dk.tabs_from_nav(nav)
    assert [(tab.name, tab.kind, tab.stat) for tab in tabs] == [
        ("Moneyline", "moneyline", None),
        ("Total Games", "total", None),
        ("Games Spread", "spread", None),
        ("Set Spread", "set_spread", None),
        ("Aces", None, "aces"),
    ]


def test_draftkings_lines_keep_full_match_boards() -> None:
    event = DkEvent("1", "Robert Strombachs vs James Trotter", "2099-12-18T04:00:00Z", "TENNIS")
    offers = [
        {
            "label": "Moneyline",
            "eventId": "1",
            "isOpen": True,
            "outcomes": [
                {"label": "Robert Strombachs", "line": None, "oddsAmerican": "+110", "oddsDecimal": "2.10"},
                {"label": "James Trotter", "line": None, "oddsAmerican": "-165", "oddsDecimal": "1.60"},
            ],
        },
        {
            "label": "1st Set Moneyline",
            "eventId": "1",
            "isOpen": True,
            "outcomes": [
                {"label": "Robert Strombachs", "line": None, "oddsAmerican": "-120", "oddsDecimal": "1.83"},
                {"label": "James Trotter", "line": None, "oddsAmerican": "+100", "oddsDecimal": "2.00"},
            ],
        },
    ]
    lines = dk.lines_from_offers(offers, {"1": event}, "moneyline")
    assert len(lines) == 2
    assert {line.market for line in lines} == {"moneyline"}
    assert {line.side for line in lines} == {"Robert Strombachs", "James Trotter"}


def test_fanduel_keeps_matches_and_drops_futures() -> None:
    assert fd.keep_event("Ognjen Milic vs Jie Cui", "ATP Challenger Nonthaburi")
    assert not fd.keep_event("Men's Australian Open 2027", "Men's Australian Open 2027")
    assert not fd.keep_event("Tournament Winner", "Wimbledon Men")


def test_fanduel_lines_map_games_and_sets() -> None:
    event = FdEvent("9", "Ognjen Milic vs Jie Cui", "2099-12-18T06:00:00Z", "TENNIS")
    markets = [
        {
            "marketName": "Total Games",
            "marketType": "TOTAL_GAMES",
            "marketStatus": "OPEN",
            "eventId": "9",
            "runners": [
                {
                    "runnerName": "Over 22.5",
                    "handicap": 22.5,
                    "runnerStatus": "ACTIVE",
                    "winRunnerOdds": {"americanDisplayOdds": {"americanOddsInt": -110}},
                },
                {
                    "runnerName": "Under 22.5",
                    "handicap": 22.5,
                    "runnerStatus": "ACTIVE",
                    "winRunnerOdds": {"americanDisplayOdds": {"americanOddsInt": -110}},
                },
            ],
        },
        {
            "marketName": "1st Set Total Games",
            "marketType": "TOTAL_GAMES",
            "marketStatus": "OPEN",
            "eventId": "9",
            "runners": [
                {
                    "runnerName": "Over 9.5",
                    "handicap": 9.5,
                    "runnerStatus": "ACTIVE",
                    "winRunnerOdds": {"americanDisplayOdds": {"americanOddsInt": -120}},
                },
                {
                    "runnerName": "Under 9.5",
                    "handicap": 9.5,
                    "runnerStatus": "ACTIVE",
                    "winRunnerOdds": {"americanDisplayOdds": {"americanOddsInt": 100}},
                },
            ],
        },
        {
            "marketName": "Set Spread",
            "marketType": "SET_HANDICAP",
            "marketStatus": "OPEN",
            "eventId": "9",
            "runners": [
                {
                    "runnerName": "Ognjen Milic",
                    "handicap": -1.5,
                    "runnerStatus": "ACTIVE",
                    "winRunnerOdds": {"americanDisplayOdds": {"americanOddsInt": 130}},
                },
                {
                    "runnerName": "Jie Cui",
                    "handicap": 1.5,
                    "runnerStatus": "ACTIVE",
                    "winRunnerOdds": {"americanDisplayOdds": {"americanOddsInt": -150}},
                },
            ],
        },
    ]
    lines = fd.lines_from_markets(markets, [event])
    assert {(line.market, line.side, line.line) for line in lines} == {
        ("total", "over", 22.5),
        ("total", "under", 22.5),
        ("set_spread", "Ognjen Milic", -1.5),
        ("set_spread", "Jie Cui", 1.5),
    }


def test_save_writes_both_books(tmp_path) -> None:
    props_path, team_path = dk.save_lines(
        [],
        [
            DkGameLine(
                market="moneyline",
                side="James Trotter",
                line=None,
                american=-165,
                event_name="Robert Strombachs vs James Trotter",
                start_time="2099-12-18T04:00:00Z",
                sport_id="TENNIS",
            )
        ],
        str(tmp_path / "props" / "draftkings_tennis.json"),
    )
    team = read_snapshot(team_path)
    props = read_snapshot(props_path)
    assert props["source"] == "DraftKings Sportsbook"
    assert props["game_lines"] == []
    assert team["game_lines"][0]["market"] == "moneyline"
    assert team_path.endswith("_team.parquet")
