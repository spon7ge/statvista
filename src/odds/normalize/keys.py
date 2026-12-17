"""Book-native quote identity.

The line is part of the key, so 24.5 and 25.5 are different quotes and a move
between them is an open plus a remove. ``format_line`` keeps that identity
stable: ``Decimal.normalize`` would otherwise emit ``2.45E+1`` for 24.50, and
``-0`` must not be a different key from ``0``.
"""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal

from src.odds.normalize.schema import NormalizedQuote

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_SIDED_MARKETS = frozenset({"moneyline", "spread"})
_TOTAL_MARKETS = frozenset({"total", "game_total"})


def slug(value: str) -> str:
    """Lowercase, strip accents, and collapse every non-alphanumeric run."""
    text = unicodedata.normalize("NFKD", value)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = _NON_ALNUM.sub("_", text.lower()).strip("_")
    return text


def format_line(line: Decimal | int | float | str | None) -> str:
    """Plain decimal for the key. ``None`` is ``-``."""
    if line is None:
        return "-"
    dec = Decimal(str(line))
    if not dec.is_finite():
        raise ValueError(f"line is not a finite number: {line!r}")
    if dec == 0:
        return "0"
    text = format(dec.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in {"", "-0"}:
        return "0"
    return text


def _subject(quote: NormalizedQuote) -> str:
    market = slug(quote.market_raw)
    if quote.kind == "game" and market in _TOTAL_MARKETS:
        return "-"
    if quote.kind == "prop":
        name = quote.subject_name
    else:
        name = quote.subject_name or quote.team
    if not name:
        return "-"
    token = slug(name)
    return token or "-"


def _side_token(quote: NormalizedQuote) -> str:
    market = slug(quote.market_raw)
    if quote.kind == "game" and market in _SIDED_MARKETS:
        return "-"
    if quote.side in {"over", "under", "pick"}:
        return quote.side
    return "-"


def quote_key(quote: NormalizedQuote) -> str:
    """Stable identity. Period ``0`` stays ``0``; only a missing period is ``-``."""
    period = quote.period if quote.period else "-"
    return "|".join(
        (
            quote.league,
            quote.kind,
            quote.book,
            quote.book_event_id or "-",
            slug(quote.market_raw),
            period,
            _subject(quote),
            _side_token(quote),
            format_line(quote.line),
            quote.variant or "-",
        )
    )
