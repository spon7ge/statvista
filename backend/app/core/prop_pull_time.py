"""Carry the scraper's pull time through the player prop boards."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Protocol, TypeVar


class TimedQuote(Protocol):
    @property
    def book(self) -> str: ...

    @property
    def scraped_at(self) -> datetime | None: ...


class TimedCluster(Protocol):
    @property
    def quotes(self) -> tuple[TimedQuote, ...]: ...


Q = TypeVar("Q", bound=TimedQuote)


def parse_pull_time(raw: Any) -> datetime | None:
    if isinstance(raw, datetime):
        parsed = raw
    elif isinstance(raw, str) and raw.strip():
        try:
            parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def with_pull_time(quotes: list[Q], rows: Iterable[dict[str, Any]]) -> list[Q]:
    times = [
        parsed
        for row in rows
        if (parsed := parse_pull_time(row.get("scraped_at"))) is not None
    ]
    if not times:
        return quotes
    latest = max(times)
    return [replace(quote, scraped_at=latest) for quote in quotes]  # type: ignore[type-var]


def selected_book_pull_time(
    clusters: Iterable[TimedCluster], anchor_book: str
) -> datetime | None:
    times = [
        quote.scraped_at
        for cluster in clusters
        for quote in cluster.quotes
        if quote.book == anchor_book and quote.scraped_at is not None
    ]
    return max(times) if times else None
