"""Turn a mapper's quotes into one board.

Books that already flag the main line (Pinnacle ``is_alternate``, ProphetX,
Novig, Kalshi props) keep that flag. Everyone else gets ``is_main`` from
``balance_score``: the two-sided line closest to -110/-110. Duplicate keys keep
the last quote. An empty input stays empty.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime
from decimal import Decimal

from src.odds.normalize.keys import format_line, quote_key, slug
from src.odds.normalize.schema import (
    BOOKS,
    LEAGUES,
    PRICING,
    SIDES,
    NormalizedQuote,
)
from src.odds.parlay_main_lines import balance_score

logger = logging.getLogger(__name__)

_GroupKey = tuple[object, ...]


def finalize_board(quotes: list[NormalizedQuote]) -> list[NormalizedQuote]:
    marked = _mark_mains(quotes)
    deduped = _dedupe(marked)
    for quote in deduped:
        _validate(quote)
    return deduped


def _mark_mains(quotes: list[NormalizedQuote]) -> list[NormalizedQuote]:
    groups: dict[_GroupKey, list[int]] = {}
    for index, quote in enumerate(quotes):
        if quote.is_main is not None:
            continue
        groups.setdefault(_group_key(quote), []).append(index)
    if not groups:
        return list(quotes)
    out = list(quotes)
    for indexes in groups.values():
        flags = _flags_for([quotes[index] for index in indexes])
        for index, flag in zip(indexes, flags):
            out[index] = replace(quotes[index], is_main=flag)
    return out


def _group_key(quote: NormalizedQuote) -> _GroupKey:
    # Home and away are one spread. Grouping by team splits -3.5 from +3.5
    # and leaves every alternate unmarked.
    market = slug(quote.market_raw)
    subject = quote.subject_name
    if quote.kind == "game" and market in {"moneyline", "spread"}:
        subject = None
    return (
        quote.league,
        quote.kind,
        quote.book,
        quote.book_event_id,
        quote.market_raw,
        quote.period,
        subject,
        quote.variant,
    )


def _flags_for(group: list[NormalizedQuote]) -> list[bool]:
    by_line: dict[str, list[NormalizedQuote]] = {}
    for quote in group:
        by_line.setdefault(_line_bucket(quote), []).append(quote)
    scored: list[tuple[float, str]] = []
    for line_key, members in by_line.items():
        pair = _pair_prices(members)
        if pair is None:
            continue
        scored.append((balance_score(pair[0], pair[1]), line_key))
    if scored:
        best = min(scored, key=lambda item: item[0])[1]
        return [_line_bucket(quote) == best for quote in group]
    # No two-sided price (PrizePicks pick'em). One number is the line we have.
    if len(by_line) == 1:
        return [True] * len(group)
    return [False] * len(group)


def _line_bucket(quote: NormalizedQuote) -> str:
    """Opposite spread numbers are the same offered line."""
    if (
        quote.kind == "game"
        and slug(quote.market_raw) == "spread"
        and quote.line is not None
    ):
        return format_line(abs(quote.line))
    return format_line(quote.line)


def _pair_prices(members: list[NormalizedQuote]) -> tuple[int, int] | None:
    prices: dict[str, int] = {}
    for quote in members:
        if quote.price_american is None:
            continue
        if quote.side in {"over", "under", "home", "away"}:
            prices[quote.side] = quote.price_american
    if "over" in prices and "under" in prices:
        return prices["over"], prices["under"]
    if "home" in prices and "away" in prices:
        return prices["home"], prices["away"]
    return None


def _dedupe(quotes: list[NormalizedQuote]) -> list[NormalizedQuote]:
    chosen: dict[str, NormalizedQuote] = {}
    order: list[str] = []
    for quote in quotes:
        key = quote_key(quote)
        if key not in chosen:
            order.append(key)
        chosen[key] = quote
    dropped = len(quotes) - len(order)
    if dropped:
        logger.info("dropped %s duplicate quote(s) on quote_key", dropped)
    return [chosen[key] for key in order]


def _validate(quote: NormalizedQuote) -> None:
    if quote.league not in LEAGUES:
        raise ValueError(f"unknown league {quote.league!r}")
    if quote.kind not in {"prop", "game"}:
        raise ValueError(f"unknown kind {quote.kind!r}")
    if quote.book not in BOOKS:
        raise ValueError(f"unknown book {quote.book!r}")
    if quote.side not in SIDES:
        raise ValueError(f"unknown side {quote.side!r}")
    if quote.pricing not in PRICING:
        raise ValueError(f"unknown pricing {quote.pricing!r}")
    if not str(quote.market_raw).strip():
        raise ValueError("market_raw is required")
    if not isinstance(quote.scraped_at, datetime):
        raise ValueError("scraped_at is required")
    if not isinstance(quote.is_main, bool):
        raise ValueError("is_main must be set before a quote is stored")
    _decimal("line", quote.line)
    _decimal("price_decimal", quote.price_decimal)
    _decimal("price_prob", quote.price_prob)
    _decimal("payout_multiplier", quote.payout_multiplier)
    _decimal("stake", quote.stake)
    if quote.pricing == "pickem" and any(
        value is not None
        for value in (
            quote.price_american,
            quote.price_decimal,
            quote.price_prob,
            quote.payout_multiplier,
        )
    ):
        raise ValueError("pickem quotes have no price")
    for label, value in (
        ("league", quote.league),
        ("kind", quote.kind),
        ("book", quote.book),
        ("book_event_id", quote.book_event_id),
        ("period", quote.period),
        ("variant", quote.variant),
    ):
        if value is not None and "|" in value:
            raise ValueError(f"{label} cannot contain '|'")


def _decimal(label: str, value: Decimal | None) -> None:
    if value is not None and not isinstance(value, Decimal):
        raise ValueError(f"{label} must be Decimal")
