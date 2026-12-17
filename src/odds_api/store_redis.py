"""Redis projection. A missing URL is disabled, not an error."""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


class RedisStore:
    def __init__(self, url: str | None, prefix: str) -> None:
        self.prefix = prefix
        self.client: Any | None = None
        if not url:
            return
        import redis

        self.client = redis.Redis.from_url(
            url,
            socket_timeout=0.5,
            socket_connect_timeout=0.5,
            decode_responses=True,
        )

    def status(self) -> str:
        if self.client is None:
            return "disabled"
        try:
            return "ok" if self.client.ping() else "down"
        except Exception:
            logger.exception("odds api redis ping failed")
            return "down"

    def members(self, league: str) -> list[tuple[str, str]] | None:
        """Board pairs, or None when Redis was supposed to answer and did not."""
        if self.client is None:
            return []
        try:
            raw = self.client.smembers(f"{self.prefix}boards:{league}")
        except Exception:
            logger.exception("odds api redis members failed league=%s", league)
            return None
        found: list[tuple[str, str]] = []
        for member in raw:
            if not isinstance(member, str) or ":" not in member:
                continue
            kind, book = member.split(":", 1)
            found.append((kind, book))
        return found

    def board(self, league: str, kind: str, book: str) -> dict[str, Any] | None:
        """The stored JSON, or None when the key is absent. Raises on a dead socket."""
        if self.client is None:
            return None
        raw = self.client.get(f"{self.prefix}board:{league}:{kind}:{book}")
        if not raw:
            return None
        loaded = json.loads(raw)
        if not isinstance(loaded, dict):
            return None
        return loaded

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
