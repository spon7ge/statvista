import json
import os
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from src.odds import load_snapshots


SCRAPED = datetime(2026, 8, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _enable_odds_writes(monkeypatch):
    """Existing cases cover the upsert path. The default runtime leaves it off."""
    monkeypatch.setenv("ODDS_WRITE_DB", "1")

PRIZEPICKS_PROJECTIONS = [
    {
        "player": "A'ja Wilson",
        "stat_type": "Points",
        "line_score": 22.5,
        "odds_type": "standard",
        "updated_at": "2026-07-31T12:00:00-04:00",
    }
]

UNDERDOG_PICKS = [
    {
        "full_name": "Caitlin Clark",
        "stat_name": "points",
        "stat_value": "19.5",
        "choice": "over",
        "american_price": "-130",
        "payout_multiplier": "0.94",
        "updated_at": "2026-07-31T23:57:11Z",
    }
]


@pytest.fixture
def mock_upsert(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(load_snapshots, "upsert_df", mock)
    monkeypatch.setattr(
        load_snapshots,
        "apply_change_filter",
        lambda table, df, league: df,
    )
    return mock


def test_snapshot_loads_skip_upsert_until_odds_write_db(monkeypatch, mock_upsert):
    monkeypatch.delenv("ODDS_WRITE_DB", raising=False)

    prizepicks = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )
    fanduel = load_snapshots.load_fanduel_snapshot(
        [
            {
                "full_name": "A'ja Wilson",
                "stat_name": "Points",
                "stat_value": 22.5,
                "choice": "under",
                "american_price": -105,
            }
        ],
        league="wnba",
        scraped_at=SCRAPED,
    )

    assert prizepicks == 0
    assert fanduel == 0
    mock_upsert.assert_not_called()


def test_nba_and_nfl_snapshot_loads_do_not_upsert(mock_upsert):
    fanduel_pick = [
        {
            "full_name": "Jayson Tatum",
            "stat_name": "Points",
            "stat_value": 27.5,
            "choice": "over",
            "american_price": -110,
        }
    ]
    nba = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="nba", scraped_at=SCRAPED
    )
    nfl = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="nfl", scraped_at=SCRAPED
    )
    fanduel = load_snapshots.load_fanduel_snapshot(
        fanduel_pick, league="nba", scraped_at=SCRAPED
    )
    draftkings = load_snapshots.load_draftkings_snapshot(
        fanduel_pick, league="nfl", scraped_at=SCRAPED
    )

    assert nba == nfl == fanduel == draftkings == 0
    mock_upsert.assert_not_called()

    wnba = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )
    assert wnba == 1
    assert mock_upsert.call_args[0][0] == "wnba_prizepicks"


def test_load_prizepicks_snapshot_calls_upsert(mock_upsert):
    count = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )

    assert count == 1
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_prizepicks"
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 1
    assert df.iloc[0]["player_name"] == "A'ja Wilson"
    assert df.iloc[0]["league"] == "wnba"
    assert df.iloc[0]["line_score"] == 22.5

    kwargs = mock_upsert.call_args[1]
    assert kwargs["schema"] == "odds"
    assert kwargs["lineage_col"] == "fetched_at"
    assert kwargs["conflict_cols"] == [
        "league",
        "player_name",
        "stat_type",
        "odds_type",
        "line_score",
        "scraped_at",
    ]


def test_load_prizepicks_snapshot_mlb_uses_mlb_table(mock_upsert):
    count = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="mlb", scraped_at=SCRAPED
    )

    assert count == 1
    table, df = mock_upsert.call_args[0]
    assert table == "mlb_prizepicks"
    assert df.iloc[0]["league"] == "mlb"


def test_load_prizepicks_nba_stays_on_disk(mock_upsert):
    assert load_snapshots._prizepicks_table("nba") == "nba_prizepicks"
    count = load_snapshots.load_prizepicks_snapshot(
        [{"player": "A", "stat_type": "Points", "line_score": 20.5, "odds_type": "standard"}],
        league="nba",
        scraped_at=SCRAPED,
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prizepicks_nfl_stays_on_disk(mock_upsert):
    assert load_snapshots._prizepicks_table("nfl") == "nfl_prizepicks"
    count = load_snapshots.load_prizepicks_snapshot(
        [{"player": "A", "stat_type": "Pass Yards", "line_score": 250.5, "odds_type": "standard"}],
        league="nfl",
        scraped_at=SCRAPED,
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prizepicks_tennis_publishes_without_a_legacy_table(monkeypatch, mock_upsert):
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    seen = []

    def capture(league, book, quotes, **kwargs):
        seen.append((league, book, len(list(quotes)), kwargs.get("kinds")))
        return None

    monkeypatch.setattr("src.odds.ingest.publish", capture)
    count = load_snapshots.load_prizepicks_snapshot(
        [{"player": "A", "stat_type": "Aces", "line_score": 6.5, "odds_type": "standard"}],
        league="tennis",
        scraped_at=SCRAPED,
    )
    assert count == 0
    assert seen == [("tennis", "prizepicks", 1, ("prop",))]
    mock_upsert.assert_not_called()


def test_load_prizepicks_snapshot_empty_returns_zero(mock_upsert):
    count = load_snapshots.load_prizepicks_snapshot([], league="wnba", scraped_at=SCRAPED)
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prizepicks_skips_unchanged_quotes(mock_upsert, monkeypatch):
    monkeypatch.setattr(
        load_snapshots,
        "apply_change_filter",
        lambda table, df, league: df.iloc[0:0],
    )
    count = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prizepicks_upserts_when_filter_keeps_rows(mock_upsert, monkeypatch):
    def keep_all(table, df, league):
        return df

    monkeypatch.setattr(load_snapshots, "apply_change_filter", keep_all)
    count = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )
    assert count == 1
    mock_upsert.assert_called_once()


def test_load_prizepicks_snapshot_skip_db(monkeypatch, mock_upsert):
    monkeypatch.setenv("PRIZEPICKS_SKIP_DB", "1")
    count = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


@pytest.mark.parametrize("skip_value", ["true", "yes", "TRUE"])
def test_load_prizepicks_snapshot_skip_db_truthy(monkeypatch, mock_upsert, skip_value):
    monkeypatch.setenv("PRIZEPICKS_SKIP_DB", skip_value)
    count = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_underdog_snapshot_calls_upsert(mock_upsert):
    count = load_snapshots.load_underdog_snapshot(
        UNDERDOG_PICKS, league="wnba", scraped_at=SCRAPED
    )

    assert count == 1
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_underdogs"
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 1
    assert df.iloc[0]["player_name"] == "Caitlin Clark"
    assert df.iloc[0]["side"] == "over"
    assert df.iloc[0]["line_score"] == 19.5
    assert df.iloc[0]["payout_multiplier"] == 0.94

    kwargs = mock_upsert.call_args[1]
    assert kwargs["schema"] == "odds"
    assert kwargs["lineage_col"] == "fetched_at"
    assert kwargs["conflict_cols"] == [
        "league",
        "player_name",
        "stat_name",
        "side",
        "line_score",
        "scraped_at",
    ]


def test_load_underdog_snapshot_mlb_uses_mlb_table(mock_upsert):
    count = load_snapshots.load_underdog_snapshot(
        UNDERDOG_PICKS, league="mlb", scraped_at=SCRAPED
    )

    assert count == 1
    table, df = mock_upsert.call_args[0]
    assert table == "mlb_underdogs"
    assert df.iloc[0]["league"] == "mlb"


def test_load_underdog_nba_stays_on_disk(mock_upsert):
    assert load_snapshots._underdog_table("nba") == "nba_underdogs"
    count = load_snapshots.load_underdog_snapshot(
        UNDERDOG_PICKS, league="nba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_underdog_nfl_stays_on_disk(mock_upsert):
    assert load_snapshots._underdog_table("nfl") == "nfl_underdogs"
    count = load_snapshots.load_underdog_snapshot(
        UNDERDOG_PICKS, league="nfl", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_draftkings_snapshot_nba(mock_upsert):
    picks = [
        {
            "full_name": "Jayson Tatum",
            "stat_name": "Points",
            "stat_value": 27.5,
            "choice": "over",
            "american_price": -110,
        }
    ]
    n = load_snapshots.load_draftkings_snapshot(
        picks, league="wnba", scraped_at=SCRAPED
    )
    assert n == 1
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_draftkings"
    assert df.iloc[0]["player_name"] == "Jayson Tatum"
    assert df.iloc[0]["market_type"] == "Points"
    assert df.iloc[0]["side"] == "over"
    assert df.iloc[0]["american_price"] == -110


def test_load_draftkings_mlb_uses_mlb_table(mock_upsert):
    picks = [
        {
            "full_name": "William Contreras",
            "stat_name": "Hits",
            "stat_value": 0.5,
            "choice": "over",
            "american_price": -125,
        }
    ]
    count = load_snapshots.load_draftkings_snapshot(
        picks, league="mlb", scraped_at=SCRAPED
    )
    assert count == 1
    table, df = mock_upsert.call_args[0]
    assert table == "mlb_draftkings"
    assert df.iloc[0]["league"] == "mlb"
    assert df.iloc[0]["market_type"] == "Hits"


def test_load_draftkings_nfl_uses_nfl_table(mock_upsert):
    picks = [
        {
            "full_name": "Patrick Mahomes",
            "stat_name": "passing_yards",
            "stat_value": 275.5,
            "choice": "over",
            "american_price": -115,
        }
    ]
    assert load_snapshots._draftkings_table("nfl") == "nfl_draftkings"
    count = load_snapshots.load_draftkings_snapshot(
        picks, league="nfl", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_fanduel_snapshot_wnba_keeps_wnba_table(mock_upsert):
    picks = [
        {
            "full_name": "A'ja Wilson",
            "stat_name": "Points",
            "stat_value": 22.5,
            "choice": "under",
            "american_price": -105,
        }
    ]
    load_snapshots.load_fanduel_snapshot(picks, league="wnba", scraped_at=SCRAPED)
    assert mock_upsert.call_args[0][0] == "wnba_fanduel"


def test_load_fanduel_mlb_uses_mlb_table(mock_upsert):
    picks = [
        {
            "full_name": "William Contreras",
            "stat_name": "Hits",
            "stat_value": 0.5,
            "choice": "over",
            "american_price": -125,
        }
    ]
    count = load_snapshots.load_fanduel_snapshot(
        picks, league="mlb", scraped_at=SCRAPED
    )
    assert count == 1
    table, df = mock_upsert.call_args[0]
    assert table == "mlb_fanduel"
    assert df.iloc[0]["league"] == "mlb"
    assert df.iloc[0]["market_type"] == "Hits"


def test_load_fanduel_nfl_uses_nfl_table(mock_upsert):
    picks = [
        {
            "full_name": "Patrick Mahomes",
            "stat_name": "passing_yards",
            "stat_value": 275.5,
            "choice": "over",
            "american_price": -115,
        }
    ]
    assert load_snapshots._fanduel_table("nfl") == "nfl_fanduel"
    count = load_snapshots.load_fanduel_snapshot(picks, league="nfl", scraped_at=SCRAPED)
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_underdog_snapshot_dedupes_conflict_keys(mock_upsert):
    """Duplicate PK rows in one INSERT trigger Postgres CardinalityViolation."""
    picks = [
        {
            "full_name": "Erica Wheeler",
            "stat_name": "rebounds",
            "stat_value": "3.5",
            "choice": "over",
            "american_price": "-110",
            "payout_multiplier": "0.94",
            "updated_at": "2026-07-31T23:57:11Z",
        },
        {
            "full_name": "Erica Wheeler",
            "stat_name": "rebounds",
            "stat_value": "3.5",
            "choice": "over",
            "american_price": "-105",
            "payout_multiplier": "0.95",
            "updated_at": "2026-07-31T23:58:00Z",
        },
    ]
    count = load_snapshots.load_underdog_snapshot(
        picks, league="wnba", scraped_at=SCRAPED
    )
    assert count == 1
    _table, df = mock_upsert.call_args[0]
    assert len(df) == 1
    assert df.iloc[0]["american_price"] == -105


def test_load_underdog_snapshot_empty_returns_zero(mock_upsert):
    count = load_snapshots.load_underdog_snapshot([], league="wnba", scraped_at=SCRAPED)
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_underdog_snapshot_skip_db(monkeypatch, mock_upsert):
    monkeypatch.setenv("UNDERDOG_SKIP_DB", "1")
    count = load_snapshots.load_underdog_snapshot(
        UNDERDOG_PICKS, league="wnba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prizepicks_coerces_string_line_score(mock_upsert):
    projections = [
        {
            "player": "Test Player",
            "stat_type": "Rebounds",
            "line_score": "10.5",
            "odds_type": "standard",
        }
    ]
    load_snapshots.load_prizepicks_snapshot(projections, league="wnba", scraped_at=SCRAPED)
    df = mock_upsert.call_args[0][1]
    assert df.iloc[0]["line_score"] == 10.5


PARLAY_ROWS = [
    {
        "bookmaker": "fanduel",
        "player": "Rhyne Howard",
        "market_key": "player_assists",
        "market": "Assists",
        "line": 3.5,
        "over_price": -114,
        "under_price": -110,
    },
    {
        "bookmaker": "draftkings",
        "player": "Rhyne Howard",
        "market_key": "player_assists",
        "market": "Assists",
        "line": 3.5,
        "over_price": -120,
        "under_price": -110,
    },
    {
        "bookmaker": "pinnacle",
        "player": "Rhyne Howard",
        "market_key": "player_assists",
        "market": "Assists",
        "line": 3.5,
        "over_price": -108,
        "under_price": -112,
    },
    {
        "bookmaker": "prizepicks",
        "player": "Rhyne Howard",
        "market_key": "player_assists",
        "market": "Assists",
        "line": 3.5,
        "over_price": -100,
        "under_price": -100,
    },
    {
        "bookmaker": "novig",
        "player": "Rhyne Howard",
        "market_key": "player_assists",
        "market": "Assists",
        "line": 3.5,
        "over_price": -110,
        "under_price": -110,
    },
]

PARLAY_ROWS_MLB = [
    {
        "bookmaker": "draftkings",
        "player": "Aaron Judge",
        "market_key": "player_home_runs",
        "market": "Home Runs",
        "line": 0.5,
        "over_price": -120,
        "under_price": -110,
    },
    {
        "bookmaker": "kalshi",
        "player": "Aaron Judge",
        "market_key": "player_home_runs",
        "market": "Home Runs",
        "line": 0.5,
        "over_price": -105,
        "under_price": -115,
    },
]


def test_parlay_api_odds_table_routes_by_league():
    assert load_snapshots.parlay_api_odds_table("wnba") == "wnba_parlay_api_odds"
    assert load_snapshots.parlay_api_odds_table("mlb") == "mlb_parlay_api_odds"


def test_maybe_persist_parlay_props_mlb_writes_mlb_table(monkeypatch, mock_upsert):
    monkeypatch.setattr(load_snapshots, "should_persist_parlay_props", lambda **kw: True)
    counts = load_snapshots.maybe_persist_parlay_props(
        PARLAY_ROWS_MLB, league="mlb", scraped_at=SCRAPED
    )
    table, df = mock_upsert.call_args[0]
    assert table == "mlb_parlay_api_odds"
    assert "kalshi" in load_snapshots.MLB_PARLAY_PROP_SPORTSBOOKS
    assert "fliff" in load_snapshots.MLB_PARLAY_PROP_SPORTSBOOKS
    assert "kalshi" in set(df["sportsbook"])
    assert counts.get("kalshi", 0) >= 1


def test_maybe_persist_parlay_props_mlb_batter_hits_upserts_rows(
    monkeypatch, mock_upsert
):
    """Realistic Parlay MLB keys (batter_*) must produce mlb_parlay_api_odds rows."""
    monkeypatch.setattr(load_snapshots, "should_persist_parlay_props", lambda **kw: True)
    fixture = (
        Path(__file__).resolve().parents[4]
        / "backend"
        / "tests"
        / "fixtures"
        / "parlay_mlb_props_minimal.json"
    )
    rows = json.loads(fixture.read_text(encoding="utf-8"))
    counts = load_snapshots.maybe_persist_parlay_props(
        rows, league="mlb", scraped_at=SCRAPED
    )
    assert mock_upsert.called, "persist mapper dropped batter_* rows (0 upserts)"
    table, df = mock_upsert.call_args[0]
    assert table == "mlb_parlay_api_odds"
    assert len(df) > 0
    assert "batter_hits" in set(df["market_type"])
    assert counts.get("draftkings", 0) > 0


def test_maybe_persist_parlay_props_wnba_still_wnba_table(monkeypatch, mock_upsert):
    monkeypatch.setattr(load_snapshots, "should_persist_parlay_props", lambda **kw: True)
    load_snapshots.maybe_persist_parlay_props(
        PARLAY_ROWS, league="wnba", scraped_at=SCRAPED
    )
    table, _df = mock_upsert.call_args[0]
    assert table == "wnba_parlay_api_odds"


def test_maybe_persist_parlay_props_writes_books(monkeypatch, mock_upsert):
    monkeypatch.setattr(load_snapshots, "should_persist_parlay_props", lambda **kw: True)
    counts = load_snapshots.maybe_persist_parlay_props(
        PARLAY_ROWS, league="wnba", scraped_at=SCRAPED
    )
    assert counts["fanduel"] == 2
    assert counts["draftkings"] == 2
    assert "pinnacle" not in counts
    assert counts["prizepicks"] == 2
    assert counts["novig"] == 2
    assert counts["caesars"] == 0
    assert counts["betr"] == 0
    tables = {call.args[0] for call in mock_upsert.call_args_list}
    assert tables == {"wnba_parlay_api_odds"}
    assert mock_upsert.call_count == 1
    assert set(counts) == set(load_snapshots.PARLAY_PROP_SPORTSBOOKS)
    assert len(load_snapshots.PARLAY_PROP_SPORTSBOOKS) == 11
    df = mock_upsert.call_args.args[1]
    assert "sportsbook" in df.columns
    assert "pinnacle" not in set(df["sportsbook"])


def test_maybe_persist_parlay_props_skips_when_throttled(monkeypatch, mock_upsert):
    monkeypatch.setattr(load_snapshots, "should_persist_parlay_props", lambda **kw: False)
    counts = load_snapshots.maybe_persist_parlay_props(PARLAY_ROWS, league="wnba")
    assert all(v == 0 for v in counts.values())
    mock_upsert.assert_not_called()


def test_should_persist_parlay_false_when_recent(monkeypatch):
    now = datetime(2026, 8, 1, 12, 0, tzinfo=timezone.utc)
    recent = datetime(2026, 8, 1, 11, 45, tzinfo=timezone.utc)
    monkeypatch.setattr(
        load_snapshots, "latest_parlay_props_scraped_at", lambda league: recent
    )
    assert (
        load_snapshots.should_persist_parlay_props(
            league="wnba", now=now, interval_minutes=30
        )
        is False
    )


def test_parlay_persist_exclude_pinnacle_and_use_unified_table():
    assert "pinnacle" not in load_snapshots.PARLAY_PROP_SPORTSBOOKS
    assert load_snapshots.parlay_api_odds_table("wnba") == "wnba_parlay_api_odds"
    assert "sportsbook" in load_snapshots._PARLAY_API_ODDS_CONFLICT_COLS


def test_latest_parlay_props_scraped_at_uses_unified_table(monkeypatch):
    seen: list[tuple[str, str]] = []

    def fake_latest(table: str, league: str):
        seen.append((table, league))
        return datetime(2026, 8, 1, tzinfo=timezone.utc)

    monkeypatch.setattr(load_snapshots, "_latest_scraped_at", fake_latest)
    assert load_snapshots.latest_parlay_props_scraped_at("wnba") is not None
    assert seen == [("wnba_parlay_api_odds", "wnba")]


def test_latest_parlay_props_scraped_at_uses_mlb_table(monkeypatch):
    seen: list[tuple[str, str]] = []

    def fake_latest(table: str, league: str):
        seen.append((table, league))
        return datetime(2026, 8, 1, tzinfo=timezone.utc)

    monkeypatch.setattr(load_snapshots, "_latest_scraped_at", fake_latest)
    assert load_snapshots.latest_parlay_props_scraped_at("mlb") is not None
    assert seen == [("mlb_parlay_api_odds", "mlb")]


PINNACLE_GAMES = [
    {
        "participants": ["Las Vegas Aces", "Atlanta Dream"],
        "props": [
            {
                "stat": "points",
                "player": "A'ja Wilson",
                "line": 26.5,
                "american_over": -102,
                "american_under": -130,
            }
        ],
    }
]

PINNACLE_TEAM_GAMES = [
    {
        "matchup_id": 1,
        "participants": ["Las Vegas Aces", "Atlanta Dream"],
        "start_time": "2026-08-03T23:00:00Z",
        "team_markets": {
            "moneyline": [
                {
                    "period": 0,
                    "lines": [
                        {
                            "side": "home",
                            "team": "Atlanta Dream",
                            "american": -134,
                            "decimal": 1.746,
                        },
                    ],
                }
            ],
        },
    }
]


def test_load_pinnacle_props_snapshot_calls_upsert(mock_upsert):
    count = load_snapshots.load_pinnacle_props_snapshot(
        PINNACLE_GAMES, league="wnba", scraped_at=SCRAPED
    )

    assert count == 2
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_pinnacle"
    assert len(df) == 2
    assert df.iloc[0]["player_name"] == "A'ja Wilson"
    assert df.iloc[0]["market_type"] == "player_points"

    kwargs = mock_upsert.call_args[1]
    assert kwargs["schema"] == "odds"
    assert kwargs["lineage_col"] == "fetched_at"
    assert kwargs["conflict_cols"] == [
        "league",
        "player_name",
        "market_type",
        "side",
        "line_score",
        "scraped_at",
    ]


def test_load_pinnacle_props_nba_stays_on_disk(mock_upsert):
    assert load_snapshots._pinnacle_props_table("nba") == "nba_pinnacle"
    count = load_snapshots.load_pinnacle_props_snapshot(
        PINNACLE_GAMES, league="nba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_pinnacle_team_snapshot_mlb_uses_mlb_table(mock_upsert):
    count = load_snapshots.load_pinnacle_team_snapshot(
        PINNACLE_TEAM_GAMES, league="mlb", scraped_at=SCRAPED
    )
    assert count >= 1
    table, df = mock_upsert.call_args[0]
    assert table == "mlb_pinnacle_team"
    assert df.iloc[0]["league"] == "mlb"


def test_load_pinnacle_team_json_file(mock_upsert, tmp_path):
    path = tmp_path / "pinnacle_mlb_team.json"
    path.write_text(
        json.dumps(
            {
                "league": "mlb",
                "games": PINNACLE_TEAM_GAMES,
            }
        ),
        encoding="utf-8",
    )
    count = load_snapshots.load_pinnacle_team_json_file(str(path))
    assert count >= 1
    table, _df = mock_upsert.call_args[0]
    assert table == "mlb_pinnacle_team"


def test_load_pinnacle_team_snapshot_calls_upsert(mock_upsert):
    count = load_snapshots.load_pinnacle_team_snapshot(
        PINNACLE_TEAM_GAMES, league="wnba", scraped_at=SCRAPED
    )

    assert count == 1
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_pinnacle_team"
    assert len(df) == 1
    assert df.iloc[0]["market_type"] == "moneyline"
    assert df.iloc[0]["points"] is None

    kwargs = mock_upsert.call_args[1]
    assert kwargs["schema"] == "odds"
    assert kwargs["lineage_col"] == "fetched_at"
    assert kwargs["conflict_cols"] == [
        "league",
        "away_team",
        "home_team",
        "market_type",
        "period",
        "is_alternate",
        "side",
        "points",
        "scraped_at",
    ]


def test_load_pinnacle_props_routes_nfl_not_mlb(mock_upsert):
    table = load_snapshots._pinnacle_props_table("nfl")
    assert table == "nfl_pinnacle"
    assert table != "mlb_pinnacle"
    assert table != "wnba_pinnacle"
    count = load_snapshots.load_pinnacle_props_snapshot(
        PINNACLE_GAMES, league="nfl", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_pinnacle_team_routes_nfl_not_mlb(mock_upsert):
    table = load_snapshots._pinnacle_team_table("nfl")
    assert table == "nfl_pinnacle_team"
    assert table != "mlb_pinnacle_team"
    assert table != "wnba_pinnacle_team"
    count = load_snapshots.load_pinnacle_team_snapshot(
        PINNACLE_TEAM_GAMES, league="nfl", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_pinnacle_props_snapshot_skip_db(monkeypatch, mock_upsert):
    monkeypatch.setenv("PINNACLE_SKIP_DB", "1")
    count = load_snapshots.load_pinnacle_props_snapshot(
        PINNACLE_GAMES, league="wnba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_pinnacle_props_snapshot_empty_returns_zero(mock_upsert):
    count = load_snapshots.load_pinnacle_props_snapshot(
        [], league="wnba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prophetx_props_skip_db(monkeypatch, mock_upsert):
    monkeypatch.setenv("PROPHETX_SKIP_DB", "1")
    count = load_snapshots.load_prophetx_props_snapshot(
        [{"event_id": 1, "competitors": [], "props": []}],
        league="mlb",
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prophetx_team_skip_db(monkeypatch, mock_upsert):
    monkeypatch.setenv("PROPHETX_SKIP_DB", "1")
    count = load_snapshots.load_prophetx_team_snapshot(
        [{"event_id": 1, "competitors": [], "team_markets": {}}],
        league="mlb",
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prophetx_team_routes_wnba_table(monkeypatch, mock_upsert):
    monkeypatch.delenv("PROPHETX_SKIP_DB", raising=False)
    games = [
        {
            "event_id": 42,
            "competitors": [
                {"name": "Home", "seq": 0, "id": 1},
                {"name": "Away", "seq": 1, "id": 2},
            ],
            "team_markets": {
                "moneyline": [
                    {
                        "name": "Away",
                        "american": 130,
                        "line": None,
                        "stake": None,
                        "competitor_id": 2,
                    },
                    {
                        "name": "Home",
                        "american": -150,
                        "line": None,
                        "stake": None,
                        "competitor_id": 1,
                    },
                ]
            },
        }
    ]
    count = load_snapshots.load_prophetx_team_snapshot(games, league="wnba")
    assert count >= 1
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_prophetx_team"
    assert mock_upsert.call_args[1]["schema"] == "odds"
    assert len(df) >= 1


def test_load_prophetx_props_routes_wnba_table(monkeypatch, mock_upsert):
    monkeypatch.delenv("PROPHETX_SKIP_DB", raising=False)
    games = [
        {
            "event_id": 1,
            "competitors": [
                {"name": "Away", "seq": 1},
                {"name": "Home", "seq": 0},
            ],
            "props": [
                {
                    "player": "Caitlin Clark",
                    "stat": "points",
                    "line": 19.5,
                    "over": {"american": -115, "stake": 10.0},
                    "under": {"american": -105, "stake": 8.0},
                    "market_id": 99,
                    "sub_type": "player_total_points",
                    "is_main": True,
                }
            ],
        }
    ]
    count = load_snapshots.load_prophetx_props_snapshot(games, league="wnba")
    assert count >= 1
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_prophetx"
    assert mock_upsert.call_args[1]["schema"] == "odds"


def test_load_prophetx_props_routes_nba_table(monkeypatch, mock_upsert):
    monkeypatch.delenv("PROPHETX_SKIP_DB", raising=False)
    games = [
        {
            "event_id": 1,
            "competitors": [],
            "props": [
                {
                    "player": "A",
                    "stat": "points",
                    "line": 20.5,
                    "over": {"american": -110},
                }
            ],
        }
    ]
    assert load_snapshots._prophetx_props_table("nba") == "nba_prophetx"
    count = load_snapshots.load_prophetx_props_snapshot(
        games, league="nba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prophetx_props_routes_nfl_not_mlb(monkeypatch, mock_upsert):
    monkeypatch.delenv("PROPHETX_SKIP_DB", raising=False)
    games = [
        {
            "event_id": 1,
            "competitors": [
                {"name": "Away", "seq": 1},
                {"name": "Home", "seq": 0},
            ],
            "props": [
                {
                    "player": "Patrick Mahomes",
                    "stat": "passing_yards",
                    "line": 249.5,
                    "over": {"american": -115, "stake": 10.0},
                    "under": {"american": -105, "stake": 8.0},
                    "market_id": 99,
                    "sub_type": "player_pass_yds",
                    "is_main": True,
                }
            ],
        }
    ]
    table = load_snapshots._prophetx_props_table("nfl")
    assert table == "nfl_prophetx"
    assert table != "mlb_prophetx"
    count = load_snapshots.load_prophetx_props_snapshot(games, league="nfl")
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_prophetx_team_routes_nfl_not_mlb(monkeypatch, mock_upsert):
    monkeypatch.delenv("PROPHETX_SKIP_DB", raising=False)
    games = [
        {
            "event_id": 42,
            "competitors": [
                {"name": "Home", "seq": 0, "id": 1},
                {"name": "Away", "seq": 1, "id": 2},
            ],
            "team_markets": {
                "moneyline": [
                    {
                        "name": "Away",
                        "american": 130,
                        "line": None,
                        "stake": None,
                        "competitor_id": 2,
                    },
                    {
                        "name": "Home",
                        "american": -150,
                        "line": None,
                        "stake": None,
                        "competitor_id": 1,
                    },
                ]
            },
        }
    ]
    table = load_snapshots._prophetx_team_table("nfl")
    assert table == "nfl_prophetx_team"
    assert table != "mlb_prophetx_team"
    count = load_snapshots.load_prophetx_team_snapshot(games, league="nfl")
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_novig_props_skip_db(monkeypatch, mock_upsert):
    monkeypatch.setenv("NOVIG_SKIP_DB", "1")
    count = load_snapshots.load_novig_props_snapshot(
        [{"event_id": "uuid", "competitors": [], "props": []}],
        league="mlb",
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_novig_team_skip_db(monkeypatch, mock_upsert):
    monkeypatch.setenv("NOVIG_SKIP_DB", "1")
    count = load_snapshots.load_novig_team_snapshot(
        [{"event_id": "uuid", "competitors": [], "team_markets": {}}],
        league="mlb",
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_novig_props_routes_wnba_table(monkeypatch, mock_upsert):
    monkeypatch.delenv("NOVIG_SKIP_DB", raising=False)
    games = [
        {
            "event_id": "uuid-1",
            "competitors": [
                {"name": "Home", "seq": 0},
                {"name": "Away", "seq": 1},
            ],
            "props": [
                {
                    "player": "A",
                    "stat": "points",
                    "line": 20.5,
                    "over": {"american": -110, "stake": 10.0},
                    "under": None,
                    "market_id": "m1",
                    "sub_type": "points",
                    "is_main": True,
                }
            ],
        }
    ]
    count = load_snapshots.load_novig_props_snapshot(games, league="wnba")
    assert count >= 1
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_novig"
    assert mock_upsert.call_args[1]["schema"] == "odds"
    assert len(df) >= 1


def test_load_novig_props_routes_nba_table(monkeypatch, mock_upsert):
    monkeypatch.delenv("NOVIG_SKIP_DB", raising=False)
    games = [
        {
            "event_id": "uuid-1",
            "competitors": [],
            "props": [
                {
                    "player": "A",
                    "stat": "points",
                    "line": 20.5,
                    "over": {"american": -110},
                }
            ],
        }
    ]
    assert load_snapshots._novig_props_table("nba") == "nba_novig"
    count = load_snapshots.load_novig_props_snapshot(
        games, league="nba", scraped_at=SCRAPED
    )
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_novig_team_routes_wnba_table(monkeypatch, mock_upsert):
    monkeypatch.delenv("NOVIG_SKIP_DB", raising=False)
    games = [
        {
            "event_id": "uuid-1",
            "competitors": [
                {"name": "Home", "seq": 0},
                {"name": "Away", "seq": 1},
            ],
            "team_markets": {
                "moneyline": [
                    {"name": "Away", "american": 130, "line": None, "stake": None},
                    {"name": "Home", "american": -150, "line": None, "stake": None},
                ]
            },
        }
    ]
    count = load_snapshots.load_novig_team_snapshot(games, league="wnba")
    assert count >= 1
    mock_upsert.assert_called_once()
    table, df = mock_upsert.call_args[0]
    assert table == "wnba_novig_team"
    assert mock_upsert.call_args[1]["schema"] == "odds"
    assert len(df) >= 1


def test_load_novig_props_still_routes_mlb(monkeypatch, mock_upsert):
    monkeypatch.delenv("NOVIG_SKIP_DB", raising=False)
    games = [
        {
            "event_id": "uuid-1",
            "competitors": [
                {"name": "Home", "seq": 0},
                {"name": "Away", "seq": 1},
            ],
            "props": [
                {
                    "player": "A",
                    "stat": "hits",
                    "line": 0.5,
                    "over": {"american": -110, "stake": None},
                    "under": None,
                    "market_id": "m1",
                    "sub_type": "hits",
                    "is_main": True,
                }
            ],
        }
    ]
    count = load_snapshots.load_novig_props_snapshot(games, league="mlb")
    assert count >= 1
    table, _df = mock_upsert.call_args[0]
    assert table == "mlb_novig"


def test_load_novig_props_routes_nfl_not_mlb(monkeypatch, mock_upsert):
    monkeypatch.delenv("NOVIG_SKIP_DB", raising=False)
    games = [
        {
            "event_id": "uuid-1",
            "competitors": [
                {"name": "Home", "seq": 0},
                {"name": "Away", "seq": 1},
            ],
            "props": [
                {
                    "player": "A",
                    "stat": "passing_yards",
                    "line": 249.5,
                    "over": {"american": -110, "stake": None},
                    "under": None,
                    "market_id": "m1",
                    "sub_type": "passing_yards",
                    "is_main": True,
                }
            ],
        }
    ]
    table = load_snapshots._novig_props_table("nfl")
    assert table == "nfl_novig"
    assert table != "mlb_novig"
    count = load_snapshots.load_novig_props_snapshot(games, league="nfl")
    assert count == 0
    mock_upsert.assert_not_called()


def test_load_novig_team_routes_nfl_not_mlb(monkeypatch, mock_upsert):
    monkeypatch.delenv("NOVIG_SKIP_DB", raising=False)
    games = [
        {
            "event_id": "uuid-1",
            "competitors": [
                {"name": "Home", "seq": 0},
                {"name": "Away", "seq": 1},
            ],
            "team_markets": {
                "moneyline": [
                    {"name": "Away", "american": 130, "line": None, "stake": None},
                    {"name": "Home", "american": -150, "line": None, "stake": None},
                ]
            },
        }
    ]
    table = load_snapshots._novig_team_table("nfl")
    assert table == "nfl_novig_team"
    assert table != "mlb_novig_team"
    count = load_snapshots.load_novig_team_snapshot(games, league="nfl")
    assert count == 0
    mock_upsert.assert_not_called()


_QUOTE_MAPPERS = (
    "prizepicks_rows_to_quotes",
    "underdog_rows_to_quotes",
    "sportsbook_rows_to_quotes",
    "pinnacle_prop_rows_to_quotes",
    "pinnacle_team_rows_to_quotes",
    "exchange_prop_rows_to_quotes",
    "exchange_team_rows_to_quotes",
)


def _empty_snapshot_loaders():
    return (
        load_snapshots.load_prizepicks_snapshot,
        load_snapshots.load_underdog_snapshot,
        load_snapshots.load_draftkings_snapshot,
        load_snapshots.load_fanduel_snapshot,
        load_snapshots.load_pinnacle_props_snapshot,
        load_snapshots.load_pinnacle_team_snapshot,
        load_snapshots.load_prophetx_props_snapshot,
        load_snapshots.load_prophetx_team_snapshot,
        load_snapshots.load_novig_props_snapshot,
        load_snapshots.load_novig_team_snapshot,
    )


def _install_exploding_mappers(monkeypatch):
    def explode(*_args, **_kwargs):
        raise RuntimeError("bad row")

    for name in _QUOTE_MAPPERS:
        monkeypatch.setattr(load_snapshots, name, explode)


def test_quote_mapping_is_skipped_when_ingest_is_off(monkeypatch, mock_upsert):
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "0")
    calls = []

    def explode(*_args, **_kwargs):
        calls.append(1)
        raise RuntimeError("bad row")

    for name in _QUOTE_MAPPERS:
        monkeypatch.setattr(load_snapshots, name, explode)

    for load in _empty_snapshot_loaders():
        assert load([], league="wnba", scraped_at=SCRAPED) == 0

    assert calls == []
    mock_upsert.assert_not_called()


def test_bad_quote_row_does_not_abort_snapshot_load(monkeypatch, mock_upsert, caplog):
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    _install_exploding_mappers(monkeypatch)

    with caplog.at_level("ERROR"):
        count = load_snapshots.load_prizepicks_snapshot(
            PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
        )

    assert count == 1
    mock_upsert.assert_called_once()
    assert "odds ingest failed" in caplog.text
    assert "bad row" in caplog.text

    mock_upsert.reset_mock()
    for load in _empty_snapshot_loaders():
        assert load([], league="wnba", scraped_at=SCRAPED) == 0
    mock_upsert.assert_not_called()


def test_enabled_ingest_publishes_mapped_quotes(monkeypatch, mock_upsert):
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    seen = []

    def capture(league, book, quotes, **kwargs):
        seen.append((league, book, list(quotes), kwargs.get("kinds")))
        return None

    monkeypatch.setattr("src.odds.ingest.publish", capture)

    count = load_snapshots.load_prizepicks_snapshot(
        PRIZEPICKS_PROJECTIONS, league="wnba", scraped_at=SCRAPED
    )

    assert count == 1
    assert len(seen) == 1
    league, book, quotes, kinds = seen[0]
    assert (league, book, kinds) == ("wnba", "prizepicks", ("prop",))
    assert quotes
    mock_upsert.assert_called_once()
