"""Unit tests for WNBA ProphetX scraper helpers (no live network)."""

from __future__ import annotations

import importlib.util
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_SCRAPER_PATH = Path(__file__).resolve().parents[2] / "wnba" / "wnba_prophetx.py"


def _load_scraper():
    spec = importlib.util.spec_from_file_location("wnba_prophetx", _SCRAPER_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wnba_prophetx"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_output_filenames() -> None:
    px = _load_scraper()
    now = datetime(2026, 8, 8, 14, 30, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
    assert (
        px.output_filename("wnba", now, kind="props")
        == "prophetx_wnba_2026-08-08_143000_props.parquet"
    )
    assert (
        px.output_filename("wnba", now, kind="team")
        == "prophetx_wnba_2026-08-08_143000_team.parquet"
    )


def test_team_path_from_props() -> None:
    px = _load_scraper()
    assert (
        px.team_output_path("/tmp/prophetx_wnba_2026-08-08_143000_props.parquet")
        == "/tmp/prophetx_wnba_2026-08-08_143000_team.parquet"
    )


def test_resolve_props_output_path_default(tmp_path, monkeypatch) -> None:
    px = _load_scraper()
    monkeypatch.delenv("PROPHETX_OUTPUT", raising=False)
    monkeypatch.delenv("PROPHETX_OUTPUT_DIR", raising=False)
    monkeypatch.setattr(px, "_DEFAULT_OUTPUT_DIR", str(tmp_path))
    now = datetime(2026, 8, 8, 14, 30, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
    path = px.resolve_props_output_path(now=now)
    assert path == str(tmp_path / "prophetx_wnba_2026-08-08_143000_props.parquet")


def test_pick_main_market_line_favourite() -> None:
    px = _load_scraper()
    market = {
        "marketLines": [
            {"name": "Fixed total 18.5", "favourite": True, "selections": []},
            {"name": "Fixed total 19.5", "selections": []},
        ]
    }
    main = px.pick_main_market_line(market)
    assert main is not None
    assert main["name"] == "Fixed total 18.5"


def test_pick_main_market_line_sole() -> None:
    px = _load_scraper()
    market = {"marketLines": [{"name": "Fixed total 18.5", "selections": []}]}
    assert px.pick_main_market_line(market)["name"] == "Fixed total 18.5"


def test_pick_main_market_line_skips_ambiguous() -> None:
    px = _load_scraper()
    market = {
        "marketLines": [
            {"name": "Fixed total 18.5", "selections": []},
            {"name": "Fixed total 19.5", "selections": []},
        ]
    }
    assert px.pick_main_market_line(market) is None


def test_best_selection_takes_first() -> None:
    px = _load_scraper()
    side = [
        {"odds": -110, "stake": 50.0, "displayOdds": "-110"},
        {"odds": -120, "stake": 10.0, "displayOdds": "-120"},
    ]
    best = px.best_selection(side)
    assert best is not None
    assert best["odds"] == -110
    assert px.american_and_stake(best) == (-110, 50.0)


_MONEYLINE_MARKET = {
    "id": 251,
    "name": "Moneyline",
    "type": "moneyline",
    "subType": "moneyline",
    "status": "active",
    "selections": [
        [
            {
                "name": "Chicago Sky",
                "competitorId": 1,
                "odds": -134,
                "displayOdds": "-134",
                "line": 0,
                "stake": 100.0,
            }
        ],
        [
            {
                "name": "Indiana Fever",
                "competitorId": 2,
                "odds": 130,
                "displayOdds": "+130",
                "line": 0,
                "stake": 50.0,
            }
        ],
    ],
}

_SPREAD_MARKET = {
    "id": 252,
    "name": "Spread",
    "type": "spread",
    "subType": "spread",
    "marketLines": [
        {
            "name": "Fixed home -3.5",
            "favourite": True,
            "selections": [
                [
                    {
                        "name": "Chicago Sky",
                        "odds": -110,
                        "line": -3.5,
                        "stake": 80.0,
                    }
                ],
                [
                    {
                        "name": "Indiana Fever",
                        "odds": -110,
                        "line": 3.5,
                        "stake": 80.0,
                    }
                ],
            ],
        },
        {
            "name": "Fixed home -4.5",
            "selections": [[], []],
        },
    ],
}


def test_extract_team_markets_moneyline_and_main_spread() -> None:
    px = _load_scraper()
    out = px.extract_team_markets([_MONEYLINE_MARKET, _SPREAD_MARKET])
    assert "moneyline" in out
    assert out["moneyline"][0]["american"] == -134
    assert out["moneyline"][0]["stake"] == 100.0
    assert out["moneyline"][1]["american"] == 130
    assert "spread" in out
    assert "run_line" not in out
    assert out["spread"][0]["line"] == -3.5
    assert out["spread"][0]["american"] == -110


def test_extract_team_markets_ignores_first_half() -> None:
    px = _load_scraper()
    first_half = {
        "id": 999,
        "name": "First Half Moneyline",
        "type": "moneyline",
        "subType": "first_half_moneyline",
        "selections": [[{"name": "Chicago Sky", "odds": -105, "line": 0, "stake": 1}]],
    }
    out = px.extract_team_markets([_MONEYLINE_MARKET, first_half])
    assert "moneyline" in out
    assert "first_half_moneyline" not in out


def test_normalize_event() -> None:
    px = _load_scraper()
    event = {
        "id": 13002464,
        "name": "Indiana Fever at Chicago Sky",
        "scheduled": "2026-08-08T23:00:00Z",
        "status": "not_started",
        "competitors": [
            {"id": 1, "name": "Chicago Sky", "abbreviation": "CHI", "seq": 0},
            {"id": 2, "name": "Indiana Fever", "abbreviation": "IND", "seq": 1},
        ],
    }
    norm = px.normalize_event(event)
    assert norm["event_id"] == 13002464
    assert norm["status"] == "not_started"
    assert len(norm["competitors"]) == 2


_POINTS_PROP = {
    "id": 460000700,
    "name": "A'ja Wilson Total Points",
    "subType": "player_total_points",
    "type": "total",
    "status": "active",
    "marketLines": [
        {
            "name": "Fixed total 22.5",
            "favourite": True,
            "selections": [
                [
                    {
                        "id": 12,
                        "name": "over 22.5",
                        "odds": -120,
                        "line": 22.5,
                        "stake": 134.33,
                    }
                ],
                [
                    {
                        "id": 13,
                        "name": "under 22.5",
                        "odds": 100,
                        "line": 22.5,
                        "stake": 90.0,
                    }
                ],
            ],
        },
        {
            "name": "Fixed total 24.5",
            "selections": [
                [
                    {
                        "id": 14,
                        "name": "over 24.5",
                        "odds": 140,
                        "line": 24.5,
                        "stake": 40.0,
                    }
                ],
                [
                    {
                        "id": 15,
                        "name": "under 24.5",
                        "odds": -160,
                        "line": 24.5,
                        "stake": 55.0,
                    }
                ],
            ],
        },
    ],
}

_PRA_PROP = {
    "id": 460000701,
    "name": "A'ja Wilson Total Points, Rebounds & Assists",
    "subType": "player_total_points_rebounds_assists",
    "type": "total",
    "status": "active",
    "marketLines": [
        {
            "name": "Fixed total 34.5",
            "favourite": True,
            "selections": [
                [{"name": "over 34.5", "odds": -110, "line": 34.5, "stake": 10.0}],
                [{"name": "under 34.5", "odds": -110, "line": 34.5, "stake": 10.0}],
            ],
        }
    ],
}


def test_extract_props_main_and_alt_points() -> None:
    px = _load_scraper()
    props = px.extract_props([_POINTS_PROP, {"subType": "unknown_stat", "name": "X"}])
    assert len(props) == 2
    by_line = {row["line"]: row for row in props}
    main = by_line[22.5]
    alt = by_line[24.5]
    assert main["player"] == "A'ja Wilson"
    assert main["stat"] == "points"
    assert main["is_main"] is True
    assert main["over"]["american"] == -120
    assert alt["is_main"] is False
    assert alt["over"]["american"] == 140
    assert alt["under"]["american"] == -160


def test_extract_props_combo_pra() -> None:
    px = _load_scraper()
    props = px.extract_props([_PRA_PROP])
    assert len(props) == 1
    assert props[0]["stat"] == "points_rebounds_assists"
    assert props[0]["player"] == "A'ja Wilson"
    assert props[0]["is_main"] is True


def test_extract_props_sole_line_is_main() -> None:
    px = _load_scraper()
    market = {
        "id": 1,
        "name": "Breanna Stewart Total Rebounds",
        "subType": "player_total_rebounds",
        "marketLines": [
            {
                "name": "Fixed total 7.5",
                "selections": [
                    [{"name": "over 7.5", "odds": -110, "line": 7.5, "stake": 1}],
                    [{"name": "under 7.5", "odds": -110, "line": 7.5, "stake": 1}],
                ],
            }
        ],
    }
    props = px.extract_props([market])
    assert len(props) == 1
    assert props[0]["stat"] == "rebounds"
    assert props[0]["is_main"] is True


def test_extract_props_skips_empty_alt_selections() -> None:
    px = _load_scraper()
    market = {
        "id": 2,
        "name": "Breanna Stewart Total Assists",
        "subType": "player_total_assists",
        "marketLines": [
            {
                "name": "Fixed total 4.5",
                "favourite": True,
                "selections": [
                    [{"name": "over 4.5", "odds": -110, "line": 4.5, "stake": 1}],
                    [{"name": "under 4.5", "odds": -110, "line": 4.5, "stake": 1}],
                ],
            },
            {"name": "Fixed total 5.5", "selections": [[], []]},
        ],
    }
    props = px.extract_props([market])
    assert len(props) == 1
    assert props[0]["line"] == 4.5


class _FakeResp:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"http {self.status_code}")

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, routes: dict[str, list]):
        self.routes = routes
        self.calls: list[tuple[str, dict | None]] = []

    def get(self, url, params=None, timeout=60, headers=None):
        self.calls.append((url, params))
        key = url
        queue = self.routes.get(key) or self.routes.get(url.split("?")[0])
        assert queue, f"unexpected url {url}"
        return _FakeResp(queue.pop(0))


def test_fetch_wnba_events_paginates() -> None:
    px = _load_scraper()
    base = f"{px.BASE_URL}/trade/public/api/v1/tournaments/1600000176/events"
    session = _FakeSession(
        {
            base: [
                {"next": "cursor1", "data": [{"id": 1, "name": "A"}]},
                {"next": None, "data": [{"id": 2, "name": "B"}]},
            ]
        }
    )
    events = px.fetch_wnba_events(session)
    assert [e["id"] for e in events] == [1, 2]
    assert len(session.calls) == 2


def test_fetch_markets_batches() -> None:
    px = _load_scraper()
    url = f"{px.BASE_URL}/partner/v3/public/get_multiple_markets"
    session = _FakeSession(
        {
            url: [
                {"data": [{"eventId": 1, "markets": [{"id": 1}]}]},
                {"data": [{"eventId": 2, "markets": [{"id": 2}]}]},
            ]
        }
    )
    out = px.fetch_markets_for_events(
        session,
        [1, 2],
        market_types="moneyline,spread,total",
        batch_size=1,
    )
    by_event = {row["eventId"]: row["markets"] for row in out}
    assert by_event[1][0]["id"] == 1
    assert by_event[2][0]["id"] == 2


def test_build_game_snapshots_splits_props_and_team() -> None:
    px = _load_scraper()
    events = [
        {
            "id": 13002464,
            "name": "Indiana Fever at Chicago Sky",
            "scheduled": "2026-08-08T23:00:00Z",
            "status": "not_started",
            "competitors": [],
        }
    ]
    team_rows = [
        {"eventId": 13002464, "markets": [_MONEYLINE_MARKET, _SPREAD_MARKET]}
    ]
    prop_rows = [{"eventId": 13002464, "markets": [_POINTS_PROP, _PRA_PROP]}]
    props_games, team_games = px.build_game_snapshots(
        events, team_rows, prop_rows
    )
    assert len(props_games) == 1
    assert len(team_games) == 1
    stats = {row["stat"] for row in props_games[0]["props"]}
    assert "points" in stats
    assert "points_rebounds_assists" in stats
    assert "spread" in team_games[0]["team_markets"]
    assert "run_line" not in team_games[0]["team_markets"]
    assert "props" not in team_games[0]
    assert "team_markets" not in props_games[0]


def test_write_snapshots(tmp_path) -> None:
    px = _load_scraper()
    props_path = str(tmp_path / "prophetx_wnba_2026-08-08_143000_props.parquet")
    props_games = [{"event_id": 1, "props": []}]
    team_games = [{"event_id": 1, "team_markets": {}}]
    p_path, t_path = px.write_snapshots(
        props_games, team_games, props_path=props_path
    )
    assert p_path.endswith("_props.parquet")
    assert t_path.endswith("_team.parquet")
    from src.scrapers.snapshot_io import read_snapshot

    props_payload = read_snapshot(p_path)
    team_payload = read_snapshot(t_path)
    assert props_payload["snapshot_kind"] == "props"
    assert team_payload["snapshot_kind"] == "team"
    assert props_payload["league"] == "wnba"
    assert props_payload["tournament_id"] == 1600000176
    assert props_payload["source"] == "prophetx"


def test_load_postgres_snapshots_upserts_wnba_team(monkeypatch, caplog) -> None:
    px = _load_scraper()
    calls: list[tuple] = []

    def fake_load(games, *, league, scraped_at=None):
        calls.append((games, league, scraped_at))
        return 2

    monkeypatch.setattr(
        "src.odds.load_snapshots.load_prophetx_team_snapshot",
        fake_load,
        raising=False,
    )
    # Path used inside load_postgres after dynamic import
    import src.odds.load_snapshots as load_mod

    monkeypatch.setattr(load_mod, "load_prophetx_team_snapshot", fake_load)

    team_games = [{"event_id": 1, "team_markets": {}}]
    with caplog.at_level(logging.INFO):
        px.load_postgres_snapshots(
            [{"event_id": 1, "props": []}],
            team_games,
            props_path="/tmp/props.json",
            team_path="/tmp/team.json",
        )

    assert len(calls) == 1
    assert calls[0][0] is team_games
    assert calls[0][1] == "wnba"
    assert "upserted team=2" in caplog.text.lower() or "team=2" in caplog.text

