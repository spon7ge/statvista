"""Response bodies. Decimals become JSON numbers; timestamps stay ISO-8601."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from src.odds_api.liveness import age_seconds


def _iso(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _parse_time(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            from datetime import timezone

            return value.replace(tzinfo=timezone.utc)
        return value
    text = str(value).replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        from datetime import timezone

        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def public_quote(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "quote_key": raw.get("quote_key"),
        "book": raw.get("book"),
        "book_event_id": raw.get("book_event_id"),
        "start_time": _iso(raw.get("start_time")),
        "home_team": raw.get("home_team"),
        "away_team": raw.get("away_team"),
        "market_raw": raw.get("market_raw"),
        "period": raw.get("period"),
        "subject_name": raw.get("subject_name"),
        "team": raw.get("team"),
        "side": raw.get("side"),
        "line": _number(raw.get("line")),
        "variant": raw.get("variant"),
        "is_main": bool(raw.get("is_main")),
        "pricing": raw.get("pricing"),
        "price_american": _int(raw.get("price_american")),
        "price_decimal": _number(raw.get("price_decimal")),
        "price_prob": _number(raw.get("price_prob")),
        "payout_multiplier": _number(raw.get("payout_multiplier")),
        "stake": _number(raw.get("stake")),
        "changed_at": _iso(raw.get("changed_at")),
        "line_updated_at": _iso(raw.get("line_updated_at")),
        "scraped_at": _iso(raw.get("scraped_at")),
        "_start": _parse_time(raw.get("start_time")),
        "_scraped_at": _parse_time(raw.get("scraped_at")),
    }


def board_body(
    *,
    book: str,
    kind: str,
    scraped_at: datetime,
    now: datetime,
    completeness: str,
    n: int,
    served: bool,
    store: str,
    stale: bool,
) -> dict[str, Any]:
    age = age_seconds(scraped_at, now)
    return {
        "book": book,
        "kind": kind,
        "scraped_at": scraped_at.isoformat(),
        "age_s": age,
        "stale": stale,
        "completeness": completeness,
        "n": n,
        "served": served,
        "store": store,
    }


def strip_private(quote: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in quote.items() if not key.startswith("_")}


class QuoteOut(BaseModel):
    model_config = ConfigDict(extra="ignore")

    quote_key: str
    book: str
    book_event_id: str | None = None
    start_time: str | None = None
    home_team: str | None = None
    away_team: str | None = None
    market_raw: str
    period: str | None = None
    subject_name: str | None = None
    team: str | None = None
    side: str
    line: float | None = None
    variant: str | None = None
    is_main: bool
    pricing: str
    price_american: int | None = None
    price_decimal: float | None = None
    price_prob: float | None = None
    payout_multiplier: float | None = None
    stake: float | None = None
    changed_at: str | None = None
    line_updated_at: str | None = None
    scraped_at: str


class BoardOut(BaseModel):
    book: str
    kind: str
    scraped_at: str
    age_s: int
    stale: bool
    completeness: str
    n: int
    served: bool
    store: str


class QuotesOut(BaseModel):
    league: str
    kind: str
    as_of: str
    degraded: list[str]
    boards: list[BoardOut]
    quotes: list[QuoteOut]


class BoardsOut(BaseModel):
    league: str
    as_of: str
    degraded: list[str]
    boards: list[BoardOut]


class HealthOut(BaseModel):
    redis: str
    postgres: str


def dump_quotes(body: dict[str, Any]) -> dict[str, Any]:
    return QuotesOut.model_validate(body).model_dump()


def dump_boards(body: dict[str, Any]) -> dict[str, Any]:
    return BoardsOut.model_validate(body).model_dump()


def dump_health(body: dict[str, Any]) -> dict[str, Any]:
    return HealthOut.model_validate(body).model_dump()


class ClosingPriceOut(BaseModel):
    model_config = ConfigDict(extra="ignore")

    quote_key: str
    line: float | None = None
    price_american: int | None = None
    is_main: bool | None = None
    scraped_at: str


class ClosingOutcomeOut(BaseModel):
    model_config = ConfigDict(extra="ignore")

    book: str
    book_event_id: str | None = None
    market_raw: str
    subject_name: str | None = None
    side: str
    home_team: str | None = None
    away_team: str | None = None
    open: ClosingPriceOut | None = None
    closing: ClosingPriceOut | None = None
    moves: int


class ClosingOut(BaseModel):
    league: str
    kind: str
    date: str
    outcomes: list[ClosingOutcomeOut]


def dump_closing(body: dict[str, Any]) -> dict[str, Any]:
    return ClosingOut.model_validate(body).model_dump()
