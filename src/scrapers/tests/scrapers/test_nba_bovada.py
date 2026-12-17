"""Unit tests for Bovada NBA coupon unwrapping (no live network)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRAPER_PATH = Path(__file__).resolve().parents[2] / "nba" / "nba_bovada.py"


def _load_scraper():
    spec = importlib.util.spec_from_file_location("nba_bovada", _SCRAPER_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["nba_bovada"] = mod
    spec.loader.exec_module(mod)
    return mod


bv = _load_scraper()

_COUPON = [
    {
        "path": [
            {"id": "2958468", "link": "/basketball/nba", "description": "NBA"},
        ],
        "events": [
            {
                "id": "34774816",
                "description": "Los Angeles Lakers @ Minnesota Timberwolves",
                "link": "/basketball/nba/los-angeles-lakers-minnesota-timberwolves",
            },
            {
                "id": "34808026",
                "description": "Dallas Mavericks @ Philadelphia 76ers",
                "link": "/basketball/nba/dallas-mavericks-philadelphia-76ers",
            },
        ],
    }
]


class _Session:
    def close(self) -> None:
        return None


def test_bovada_imports_without_missing_snapshot_loaders() -> None:
    """The NBA scraper must load even though the snapshot loaders do not exist yet."""
    assert bv.BovadaScraper is not None
    source = _SCRAPER_PATH.read_text(encoding="utf-8")
    assert "load_bovada_props_snapshot" not in source
    assert "load_bovada_team_snapshot" not in source


def test_extract_events_unwraps_coupon_blocks() -> None:
    events = bv.extract_events(_COUPON)

    assert [event["id"] for event in events] == ["34774816", "34808026"]


def test_extract_events_keeps_a_bare_event_list() -> None:
    events = bv.extract_events(_COUPON[0]["events"])

    assert [event["id"] for event in events] == ["34774816", "34808026"]


def test_extract_events_keeps_dict_wrapper() -> None:
    events = bv.extract_events({"events": _COUPON[0]["events"]})

    assert [event["id"] for event in events] == ["34774816", "34808026"]


def test_discover_events_returns_games_inside_coupon_blocks(monkeypatch) -> None:
    monkeypatch.setattr(bv, "request_json", lambda *args, **kwargs: _COUPON)
    monkeypatch.setattr(bv, "make_session", _Session)

    events = bv.BovadaScraper().discover_events()

    assert [event["id"] for event in events] == ["34774816", "34808026"]


def test_fetch_event_detail_reads_coupon_json_event(monkeypatch) -> None:
    captured: dict[str, str] = {}
    detail_event = {
        "id": "34774816",
        "link": "/basketball/nba/los-angeles-lakers-minnesota-timberwolves",
        "displayGroups": [
            {"description": "Game Lines", "markets": []},
        ],
    }

    def fake_request(_session, url, **kwargs):
        captured["url"] = url
        return [{"path": _COUPON[0]["path"], "events": [detail_event]}]

    monkeypatch.setattr(bv, "request_json", fake_request)
    monkeypatch.setattr(bv, "make_session", _Session)

    summary = {
        "id": "34774816",
        "link": "/basketball/nba/los-angeles-lakers-minnesota-timberwolves",
    }
    _event, detail, status = bv.fetch_event_detail(
        summary,
        domain="bovada.lv",
        timeout=1,
        retries=0,
    )

    assert status == "success"
    assert captured["url"] == (
        "https://www.bovada.lv/services/sports/event/coupon/events/A/description"
        "/basketball/nba/los-angeles-lakers-minnesota-timberwolves"
    )
    assert detail["id"] == "34774816"
    assert detail["displayGroups"][0]["description"] == "Game Lines"


def _price(*, american: str, handicap: str | None = None) -> dict:
    price = {"american": american, "decimal": "1.91"}
    if handicap is not None:
        price["handicap"] = handicap
    return price


def test_parse_game_keeps_game_lines_and_player_points_apart() -> None:
    detail = {
        "id": "34774816",
        "description": "Los Angeles Lakers @ Minnesota Timberwolves",
        "displayGroups": [
            {
                "description": "Game Lines",
                "markets": [
                    {
                        "id": "ml",
                        "description": "Moneyline",
                        "outcomes": [
                            {
                                "description": "Los Angeles Lakers",
                                "type": "A",
                                "price": _price(american="-155"),
                            },
                            {
                                "description": "Minnesota Timberwolves",
                                "type": "H",
                                "price": _price(american="120"),
                            },
                        ],
                    },
                    {
                        "id": "spread",
                        "description": "Point Spread",
                        "outcomes": [
                            {
                                "description": "Los Angeles Lakers",
                                "type": "A",
                                "price": _price(american="-110", handicap="3.5"),
                            },
                            {
                                "description": "Minnesota Timberwolves",
                                "type": "H",
                                "price": _price(american="-110", handicap="-3.5"),
                            },
                        ],
                    },
                    {
                        "id": "total",
                        "description": "Total",
                        "outcomes": [
                            {
                                "description": "Over",
                                "type": "O",
                                "price": _price(american="-105", handicap="225.5"),
                            },
                            {
                                "description": "Under",
                                "type": "U",
                                "price": _price(american="-115", handicap="225.5"),
                            },
                        ],
                    },
                ],
            },
            {
                "description": "Game Props",
                "markets": [
                    {
                        "id": "quarters",
                        "description": "To Win 2 or more quarters",
                        "outcomes": [
                            {
                                "description": "Los Angeles Lakers",
                                "type": "A",
                                "price": _price(american="-150"),
                            }
                        ],
                    }
                ],
            },
            {
                "description": "Player Points",
                "markets": [
                    {
                        "id": "reaves-pts",
                        "description": "Total Points - Austin Reaves (LAL)",
                        "outcomes": [
                            {
                                "description": "Over",
                                "type": "O",
                                "price": _price(american="-120", handicap="19.5"),
                            },
                            {
                                "description": "Under",
                                "type": "U",
                                "price": _price(american="-110", handicap="19.5"),
                            },
                        ],
                    }
                ],
            },
        ],
    }

    game = bv.parse_game(
        {"id": "34774816"},
        detail,
        domain="bovada.lv",
        detail_status="success",
    )

    assert len(game["team_markets"]["moneyline"]) == 1
    moneyline = game["team_markets"]["moneyline"][0]["lines"]
    assert [row["team"] for row in moneyline] == [
        "Los Angeles Lakers",
        "Minnesota Timberwolves",
    ]
    assert moneyline[0]["american"] == -155
    assert moneyline[0]["side"] == "away"

    spread = game["team_markets"]["spread"][0]["lines"]
    assert spread[0]["team"] == "Los Angeles Lakers"
    assert spread[0]["points"] == 3.5

    total = game["team_markets"]["total"][0]["lines"]
    assert [row["side"] for row in total] == ["over", "under"]
    assert total[0]["points"] == 225.5
    assert total[0]["american"] == -105

    assert game["props"][0]["player"] == "Austin Reaves"
    assert game["props"][0]["stat"] == "points"
    assert game["props"][0]["line"] == 19.5
