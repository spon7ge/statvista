"""One side of one line at one book.

A quote is book-native. This package does not assign a canonical stat, player,
or event id. Pandas stays out of the path so a scrape can normalize without
building a frame.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

Kind = Literal["prop", "game"]
Pricing = Literal["american", "exchange", "dfs_multiplier", "pickem", "probability"]

BOOKS = frozenset(
    {
        "prizepicks",
        "underdog",
        "draftkings",
        "fanduel",
        "pinnacle",
        "prophetx",
        "novig",
        "kalshi",
        "polymarket",
        "bovada",
        "hardrock",
        "fanatics",
        "betmgm",
        "betrivers",
        "thescore",
        "fliff",
        "bet365",
        "caesars",
    }
)
LEAGUES = frozenset({"mlb", "nba", "wnba", "nfl"})
SIDES = frozenset({"over", "under", "pick", "home", "away"})
PRICING = frozenset(
    {"american", "exchange", "dfs_multiplier", "pickem", "probability"}
)


@dataclass(frozen=True, slots=True)
class NormalizedQuote:
    league: str
    kind: Kind
    book: str
    market_raw: str
    side: str
    pricing: Pricing
    scraped_at: datetime
    book_event_id: str | None = None
    start_time: datetime | None = None
    home_team: str | None = None
    away_team: str | None = None
    period: str | None = None
    subject_name: str | None = None
    team: str | None = None
    line: Decimal | None = None
    variant: str | None = None
    is_main: bool | None = None
    price_american: int | None = None
    price_decimal: Decimal | None = None
    price_prob: Decimal | None = None
    payout_multiplier: Decimal | None = None
    stake: Decimal | None = None
    line_updated_at: datetime | None = None
