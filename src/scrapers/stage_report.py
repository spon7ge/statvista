"""Timing and process exit codes for an odds scrape run."""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Any, Iterator

logger = logging.getLogger(__name__)


class StageReport:
    """Collect stage durations and whether JSON and the database write succeeded."""

    def __init__(self, book: str, league: str) -> None:
        self.book = book
        self.league = league
        self.stages_s: dict[str, float] = {}
        self.json_ok = False
        self.db_ok = True
        self.json_rows = 0
        self.db_rows = 0
        self.error: str | None = None
        self.rate_limits = 0

    def mark_json(self, *, ok: bool, rows: int = 0) -> None:
        self.json_ok = ok
        self.json_rows = rows

    def mark_db(self, *, ok: bool, rows: int = 0) -> None:
        self.db_ok = ok
        self.db_rows = rows

    def set_stage(self, name: str, seconds: float) -> None:
        self.stages_s[name] = seconds

    def log_and_exit_code(self) -> int:
        """Log the run and return 0 only when the snapshot and database write succeeded."""
        code = 0 if self.json_ok and self.db_ok and not self.error else 1
        payload = {
            "book": self.book,
            "league": self.league,
            "exit": code,
            "json_ok": self.json_ok,
            "json_rows": self.json_rows,
            "db_ok": self.db_ok,
            "db_rows": self.db_rows,
            "stages_s": {key: round(value, 3) for key, value in self.stages_s.items()},
            "rate_limits": self.rate_limits,
            "error": self.error,
        }
        log = logger.info if code == 0 else logger.error
        log("scrape stage report %s", payload)
        return code


@contextmanager
def stage_timer(report: StageReport, name: str) -> Iterator[None]:
    """Record elapsed seconds for ``name`` on ``report``, including when the body raises."""
    started = time.perf_counter()
    try:
        yield
    finally:
        report.set_stage(name, time.perf_counter() - started)


def retry_after_seconds(response: Any, *, default: float) -> float:
    """Seconds to wait after HTTP 429, from Retry-After when the header parses."""
    try:
        header = response.headers.get("Retry-After") if response is not None else None
    except Exception:
        header = None
    if not header:
        return default
    try:
        return max(float(header), 0.0)
    except (TypeError, ValueError):
        return default
