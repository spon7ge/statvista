"""Kalshi MLB prediction helpers: matching, candle pricing, series merge, downsample."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.domains.mlb.game_detail import get_mlb_game_detail
from app.domains.mlb.schemas_game_detail import MlbGameDetail
from app.domains.mlb.schemas_kalshi_prediction import (
    MlbKalshiPrediction,
    MlbKalshiPredictionPoint,
)
from app.domains.mlb.team_names import canonical_mlb_abbrev

logger = logging.getLogger(__name__)

KALSHI_BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"
KALSHI_TIMEOUT_SECONDS = 10.0
_SUCCESS_TTL_SECONDS = 60
_FAILURE_TTL_SECONDS = 15
_CANDLE_REUSE_SECONDS = 15 * 60
_WINDOW_SECONDS = 3 * 24 * 60 * 60
_MAX_MARKET_PAGES = 20

_NY = ZoneInfo("America/New_York")
_KALSHI_EVENT_TICKER = re.compile(
    r"^KXMLBGAME-(\d{2})([A-Z]{3})(\d{2})(\d{2})(\d{2})([A-Z]{4,8})(?:G([12]))?$"
)
_KALSHI_ABBREVS = frozenset(
    {
        "ARI",
        "ATH",
        "ATL",
        "BAL",
        "BOS",
        "CHC",
        "CIN",
        "CLE",
        "COL",
        "CWS",
        "DET",
        "HOU",
        "KC",
        "LAA",
        "LAD",
        "MIA",
        "MIL",
        "MIN",
        "NYM",
        "NYY",
        "PHI",
        "PIT",
        "SD",
        "SEA",
        "SF",
        "STL",
        "TB",
        "TEX",
        "TOR",
        "WSH",
    }
)
_ABBREV_ALIASES = {
    "AZ": "ARI",
    "WAS": "WSH",
    "OAK": "ATH",
    "CHW": "CWS",
}
_MONTHS = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OCT": 10,
    "NOV": 11,
    "DEC": 12,
}
_POSTPONED_MATCH_DAYS = 3


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _close_dollars(side: Any) -> float | None:
    if not isinstance(side, dict):
        return None
    return _as_float(side.get("close_dollars"))


def candle_price(candle: dict) -> float | None:
    """Return a 0–1 yes price from close, previous, or a tight bid/ask midpoint."""
    price = candle.get("price") if isinstance(candle.get("price"), dict) else {}
    close = _as_float(price.get("close_dollars"))
    if close is not None:
        return close
    previous = _as_float(price.get("previous_dollars"))
    if previous is not None:
        return previous

    bid = _close_dollars(candle.get("yes_bid"))
    ask = _close_dollars(candle.get("yes_ask"))
    if bid is None or ask is None:
        return None
    if not (0 < bid < 1 and 0 < ask < 1):
        return None
    # Dollar quotes are decimal; binary float subtraction can exceed 0.10 by a few ulps.
    if round(ask - bid, 10) > 0.10:
        return None
    return (bid + ask) / 2


def merge_team_series(
    away: list[tuple[int, float]],
    home: list[tuple[int, float]],
) -> list[tuple[int, float, float]]:
    """Walk the union of timestamps and carry each side's last usable price."""
    away_by_ts = dict(away)
    home_by_ts = dict(home)
    timestamps = sorted(set(away_by_ts) | set(home_by_ts))

    last_away: float | None = None
    last_home: float | None = None
    merged: list[tuple[int, float, float]] = []
    for ts in timestamps:
        if ts in away_by_ts:
            last_away = away_by_ts[ts]
        if ts in home_by_ts:
            last_home = home_by_ts[ts]
        if last_away is None or last_home is None:
            continue
        merged.append((ts, last_away, last_home))
    return merged


def _sorted_unique_points(points: list[dict]) -> list[dict]:
    by_ts: dict[int, dict] = {}
    for point in points:
        by_ts[int(point["ts"])] = point
    return [by_ts[ts] for ts in sorted(by_ts)]


def downsample_timeline(points: list[dict], *, limit: int = 1000) -> list[dict]:
    """Keep first/last and per-bucket extrema so the series stays within `limit`."""
    ordered = _sorted_unique_points(points)
    if len(ordered) <= limit:
        return ordered

    first_ts = ordered[0]["ts"]
    last_ts = ordered[-1]["ts"]
    # Each bucket may keep up to six points, so stay under `limit` after the union.
    bucket_count = max(1, min(limit, limit // 6 or 1))
    if last_ts == first_ts:
        return ordered[:limit]

    span = last_ts - first_ts
    buckets: list[list[dict]] = [[] for _ in range(bucket_count)]
    for point in ordered:
        if point["ts"] >= last_ts:
            index = bucket_count - 1
        else:
            index = min(bucket_count - 1, int((point["ts"] - first_ts) * bucket_count / span))
        buckets[index].append(point)

    kept: dict[int, dict] = {}
    for bucket in buckets:
        if not bucket:
            continue
        for candidate in (
            bucket[0],
            bucket[-1],
            min(bucket, key=lambda item: item["away_win_pct"]),
            max(bucket, key=lambda item: item["away_win_pct"]),
            min(bucket, key=lambda item: item["home_win_pct"]),
            max(bucket, key=lambda item: item["home_win_pct"]),
        ):
            kept[candidate["ts"]] = candidate
    return [kept[ts] for ts in sorted(kept)]


def append_flat_endpoint(points: list[dict], *, end_ts: int) -> list[dict]:
    """Copy the last percents to `end_ts` when kickoff is later than the last point."""
    if not points:
        return []
    last = points[-1]
    if end_ts <= last["ts"]:
        return list(points)
    return [
        *points,
        {
            "ts": end_ts,
            "away_win_pct": last["away_win_pct"],
            "home_win_pct": last["home_win_pct"],
        },
    ]


def canonical_mlb_kalshi_abbrev(value: str) -> str:
    """Map Stats API/Kalshi aliases onto Kalshi MLB tricodes."""
    upper = str(value or "").strip().upper()
    mapped = _ABBREV_ALIASES.get(upper, canonical_mlb_abbrev(upper) or upper)
    return mapped if mapped in _KALSHI_ABBREVS else mapped


def _split_kalshi_sides(rest: str) -> tuple[str, str] | None:
    splits: list[tuple[str, str]] = []
    for index in range(2, len(rest) - 1):
        away = canonical_mlb_kalshi_abbrev(rest[:index])
        home = canonical_mlb_kalshi_abbrev(rest[index:])
        if away in _KALSHI_ABBREVS and home in _KALSHI_ABBREVS and away != home:
            splits.append((away, home))
    if len(splits) == 1:
        return splits[0]
    return None


def kalshi_event_parts(
    event_ticker: str,
) -> tuple[date, int, int, str, str, int | None] | None:
    """Parse `KXMLBGAME-26OCT282000MILTB` into date, ET hour/minute, teams, and DH game."""
    match = _KALSHI_EVENT_TICKER.fullmatch(str(event_ticker or "").strip().upper())
    if match is None:
        return None
    month = _MONTHS.get(match.group(2))
    if month is None:
        return None
    try:
        encoded = date(2000 + int(match.group(1)), month, int(match.group(3)))
        hour = int(match.group(4))
        minute = int(match.group(5))
    except ValueError:
        return None
    if hour > 23 or minute > 59:
        return None
    sides = _split_kalshi_sides(match.group(6))
    if sides is None:
        return None
    game_number = int(match.group(7)) if match.group(7) else None
    return encoded, hour, minute, sides[0], sides[1], game_number


def team_market_ticker(event_ticker: str, kalshi_abbrev: str) -> str:
    """Build `{event_ticker}-{kalshi_abbrev}` from Stats API or Kalshi team ids."""
    canonical = canonical_mlb_kalshi_abbrev(kalshi_abbrev)
    return f"{event_ticker}-{canonical}"


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return _as_utc(parsed)


def _event_scheduled_time(event: dict) -> datetime | None:
    for key in ("scheduled", "start_time", "occurrence_datetime"):
        parsed = _parse_datetime(event.get(key))
        if parsed is not None:
            return parsed
    markets = event.get("markets")
    if not isinstance(markets, list):
        return None
    for market in markets:
        if not isinstance(market, dict):
            continue
        for key in ("occurrence_datetime", "expected_expiration_time"):
            parsed = _parse_datetime(market.get(key))
            if parsed is not None:
                return parsed
    return None


def _ticker_start(encoded: date, hour: int, minute: int) -> datetime:
    return datetime(
        encoded.year,
        encoded.month,
        encoded.day,
        hour,
        minute,
        tzinfo=_NY,
    ).astimezone(timezone.utc)


def match_kalshi_event(
    *,
    away: str,
    home: str,
    start_time: datetime,
    events: list[dict],
    game_number: int | None = None,
) -> dict | None:
    """Match a Stats API game to a Kalshi event by teams, New York date, then start."""
    want_away = canonical_mlb_kalshi_abbrev(away)
    want_home = canonical_mlb_kalshi_abbrev(home)
    ny_date = _as_utc(start_time).astimezone(_NY).date()

    team_matches: list[tuple[dict, date, int | None, datetime]] = []
    for event in events:
        if not isinstance(event, dict):
            continue
        parts = kalshi_event_parts(str(event.get("event_ticker") or ""))
        if parts is None:
            continue
        encoded, hour, minute, event_away, event_home, encoded_game = parts
        if event_away == want_away and event_home == want_home:
            team_matches.append(
                (event, encoded, encoded_game, _ticker_start(encoded, hour, minute))
            )

    exact = [
        (event, encoded_game, ticker_start)
        for event, encoded, encoded_game, ticker_start in team_matches
        if encoded == ny_date
    ]
    if exact:
        candidates = exact
    else:
        candidates = [
            (event, encoded_game, ticker_start)
            for event, encoded, encoded_game, ticker_start in team_matches
            if abs((encoded - ny_date).days) <= _POSTPONED_MATCH_DAYS
        ]

    if game_number in (1, 2):
        numbered = [
            item for item in candidates if item[1] in (None, game_number)
        ]
        if numbered:
            candidates = numbered
        exact_game = [item for item in candidates if item[1] == game_number]
        if exact_game:
            candidates = exact_game

    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0][0]

    start_utc = _as_utc(start_time)
    timed: list[tuple[float, dict]] = []
    for event, _encoded_game, ticker_start in candidates:
        scheduled = _event_scheduled_time(event) or ticker_start
        timed.append((abs((scheduled - start_utc).total_seconds()), event))
    timed.sort(key=lambda item: item[0])
    return timed[0][1]


_cache: dict[str, dict[str, Any]] = {}
_inflight: dict[str, asyncio.Task[MlbKalshiPrediction]] = {}
_inflight_lock = asyncio.Lock()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def clear_kalshi_prediction_cache() -> None:
    _cache.clear()
    _inflight.clear()


def _iso_z(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pct(price: float) -> float:
    return round(price * 100, 4)


def _empty_payload(
    detail: MlbGameDetail,
    *,
    reason: str,
) -> MlbKalshiPrediction:
    return MlbKalshiPrediction(
        mlb_game_pk=detail.mlb_game_pk,
        source_label="Kalshi",
        kickoff=detail.start_time,
        as_of=None,
        away_win_pct=None,
        home_win_pct=None,
        timeline=[],
        unavailable_reason=reason,  # type: ignore[arg-type]
    )


def _events_from_markets(markets: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = {}
    for market in markets:
        if not isinstance(market, dict):
            continue
        event_ticker = str(market.get("event_ticker") or "").strip()
        if not event_ticker:
            continue
        grouped.setdefault(event_ticker, []).append(market)
    return [
        {"event_ticker": event_ticker, "markets": rows}
        for event_ticker, rows in grouped.items()
    ]


def _market_by_ticker(event: dict, ticker: str) -> dict | None:
    for market in event.get("markets") or []:
        if isinstance(market, dict) and str(market.get("ticker") or "") == ticker:
            return market
    return None


def _open_ts(markets: list[dict]) -> int | None:
    stamps: list[int] = []
    for market in markets:
        parsed = _parse_datetime(market.get("open_time"))
        if parsed is not None:
            stamps.append(int(parsed.timestamp()))
    return min(stamps) if stamps else None


def _windows(start_ts: int, end_ts: int) -> list[tuple[int, int]]:
    if end_ts < start_ts:
        return []
    windows: list[tuple[int, int]] = []
    cursor = start_ts
    while cursor < end_ts:
        window_end = min(cursor + _WINDOW_SECONDS, end_ts)
        windows.append((cursor, window_end))
        cursor = window_end
    if not windows:
        windows.append((start_ts, end_ts))
    return windows


def _priced_series(
    candles: list[dict],
    *,
    end_ts: int,
) -> tuple[list[tuple[int, float]], int | None]:
    by_ts: dict[int, float] = {}
    latest: int | None = None
    for candle in candles:
        if not isinstance(candle, dict):
            continue
        try:
            ts = int(candle["end_period_ts"])
        except (KeyError, TypeError, ValueError):
            continue
        if ts > end_ts:
            continue
        price = candle_price(candle)
        if price is None:
            continue
        by_ts[ts] = price
        latest = ts if latest is None else max(latest, ts)
    return [(ts, by_ts[ts]) for ts in sorted(by_ts)], latest


async def fetch_open_kalshi_markets() -> list[dict]:
    markets: list[dict] = []
    cursor: str | None = None
    async with httpx.AsyncClient(timeout=KALSHI_TIMEOUT_SECONDS) as client:
        for _ in range(_MAX_MARKET_PAGES):
            params: dict[str, str] = {
                "series_ticker": "KXMLBGAME",
                "status": "open",
            }
            if cursor:
                params["cursor"] = cursor
            response = await client.get(f"{KALSHI_BASE_URL}/markets", params=params)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise RuntimeError("Kalshi markets response was not an object")
            page = payload.get("markets")
            if isinstance(page, list):
                markets.extend(row for row in page if isinstance(row, dict))
            next_cursor = str(payload.get("cursor") or "").strip()
            if not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor
    return markets


async def _fetch_candle_page(
    client: httpx.AsyncClient,
    market_tickers: list[str],
    start_ts: int,
    end_ts: int,
) -> dict:
    response = await client.get(
        f"{KALSHI_BASE_URL}/markets/candlesticks",
        params={
            "market_tickers": ",".join(market_tickers),
            "start_ts": start_ts,
            "end_ts": end_ts,
            "period_interval": 1,
        },
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("Kalshi candlesticks response was not an object")
    return payload


async def fetch_kalshi_candles(
    market_tickers: list[str],
    start_ts: int,
    end_ts: int,
) -> dict[str, list[dict]]:
    windows = _windows(start_ts, end_ts)
    by_ticker: dict[str, dict[int, dict]] = {ticker: {} for ticker in market_tickers}
    if not windows:
        return {ticker: [] for ticker in market_tickers}

    async with httpx.AsyncClient(timeout=KALSHI_TIMEOUT_SECONDS) as client:
        pages = await asyncio.gather(
            *[
                _fetch_candle_page(client, market_tickers, window_start, window_end)
                for window_start, window_end in windows
            ]
        )

    for payload in pages:
        for market in payload.get("markets") or []:
            if not isinstance(market, dict):
                continue
            ticker = str(market.get("market_ticker") or "")
            if ticker not in by_ticker:
                continue
            for candle in market.get("candlesticks") or []:
                if not isinstance(candle, dict):
                    continue
                try:
                    ts = int(candle["end_period_ts"])
                except (KeyError, TypeError, ValueError):
                    continue
                by_ticker[ticker][ts] = candle
    return {
        ticker: [rows[ts] for ts in sorted(rows)]
        for ticker, rows in by_ticker.items()
    }


def _merge_cached_candles(
    cached: dict[str, list[dict]] | None,
    fresh: dict[str, list[dict]],
    *,
    reuse_before_ts: int | None,
) -> dict[str, list[dict]]:
    merged: dict[str, dict[int, dict]] = {ticker: {} for ticker in fresh}
    if cached and reuse_before_ts is not None:
        for ticker, candles in cached.items():
            if ticker not in merged:
                merged[ticker] = {}
            for candle in candles:
                ts = int(candle["end_period_ts"])
                if ts < reuse_before_ts:
                    merged[ticker][ts] = candle
    for ticker, candles in fresh.items():
        for candle in candles:
            merged[ticker][int(candle["end_period_ts"])] = candle
    return {
        ticker: [rows[ts] for ts in sorted(rows)]
        for ticker, rows in merged.items()
    }


def _build_success_payload(
    detail: MlbGameDetail,
    candles_by_ticker: dict[str, list[dict]],
    *,
    away_ticker: str,
    home_ticker: str,
    end_ts: int,
) -> MlbKalshiPrediction | None:
    away_series, away_latest = _priced_series(
        candles_by_ticker.get(away_ticker) or [],
        end_ts=end_ts,
    )
    home_series, home_latest = _priced_series(
        candles_by_ticker.get(home_ticker) or [],
        end_ts=end_ts,
    )
    merged = merge_team_series(away_series, home_series)
    if not merged:
        return None
    points = [
        {
            "ts": ts,
            "away_win_pct": _pct(away_price),
            "home_win_pct": _pct(home_price),
        }
        for ts, away_price, home_price in merged
    ]
    sampled = downsample_timeline(points)
    timeline = append_flat_endpoint(sampled, end_ts=end_ts)
    latest_candidates = [ts for ts in (away_latest, home_latest) if ts is not None]
    as_of_ts = max(latest_candidates) if latest_candidates else None
    last = timeline[-1]
    return MlbKalshiPrediction(
        mlb_game_pk=detail.mlb_game_pk,
        source_label="Kalshi",
        kickoff=detail.start_time,
        as_of=_iso_z(as_of_ts) if as_of_ts is not None else None,
        away_win_pct=last["away_win_pct"],
        home_win_pct=last["home_win_pct"],
        timeline=[MlbKalshiPredictionPoint(**point) for point in timeline],
        unavailable_reason=None,
    )


def _cache_entry(mlb_game_pk: str) -> dict[str, Any]:
    return _cache.setdefault(mlb_game_pk, {})


def _evict_prediction_cache(mlb_game_pk: str) -> None:
    _cache.pop(mlb_game_pk, None)


def _candles_reusable(cached: dict[str, list[dict]] | None) -> bool:
    if not cached:
        return False
    return any(cached.values())


def _has_usable_price(candles_by_ticker: dict[str, list[dict]]) -> bool:
    for candles in candles_by_ticker.values():
        for candle in candles:
            if isinstance(candle, dict) and candle_price(candle) is not None:
                return True
    return False


def _fresh_has_rows(candles_by_ticker: dict[str, list[dict]]) -> bool:
    return any(candles_by_ticker.values())


def _keep_cached_success(
    entry: dict[str, Any],
    *,
    now: datetime,
) -> MlbKalshiPrediction | None:
    cached_success = entry.get("success")
    if cached_success is None:
        return None
    entry["retry_after"] = now.timestamp() + _FAILURE_TTL_SECONDS
    return cached_success


async def _load_kalshi_prediction(detail: MlbGameDetail) -> MlbKalshiPrediction:
    mlb_game_pk = detail.mlb_game_pk
    now = _utc_now()
    now_ts = int(now.timestamp())
    kickoff = _parse_datetime(detail.start_time)
    if kickoff is None:
        raise RuntimeError("MLB game start time is missing")
    kickoff_ts = int(kickoff.timestamp())
    end_ts = min(now_ts, kickoff_ts)
    entry = _cache_entry(mlb_game_pk)

    markets = await fetch_open_kalshi_markets()
    matched = match_kalshi_event(
        away=detail.away.abbrev,
        home=detail.home.abbrev,
        start_time=kickoff,
        events=_events_from_markets(markets),
        game_number=detail.game_number,
    )
    if matched is None:
        logger.info("kalshi prediction unavailable: no_market mlb_game_pk=%s", mlb_game_pk)
        kept = _keep_cached_success(entry, now=now)
        if kept is not None:
            return kept
        payload = _empty_payload(detail, reason="no_market")
        entry["failure"] = payload
        entry["failure_expires_at"] = now.timestamp() + _FAILURE_TTL_SECONDS
        return payload

    event_ticker = str(matched.get("event_ticker") or "")
    away_ticker = team_market_ticker(event_ticker, detail.away.abbrev)
    home_ticker = team_market_ticker(event_ticker, detail.home.abbrev)
    away_market = _market_by_ticker(matched, away_ticker)
    home_market = _market_by_ticker(matched, home_ticker)
    if away_market is None or home_market is None:
        logger.info("kalshi prediction unavailable: no_market mlb_game_pk=%s", mlb_game_pk)
        kept = _keep_cached_success(entry, now=now)
        if kept is not None:
            return kept
        payload = _empty_payload(detail, reason="no_market")
        entry["failure"] = payload
        entry["failure_expires_at"] = now.timestamp() + _FAILURE_TTL_SECONDS
        return payload

    open_ts = _open_ts([away_market, home_market])
    if open_ts is None:
        logger.info("kalshi prediction unavailable: no_market mlb_game_pk=%s", mlb_game_pk)
        kept = _keep_cached_success(entry, now=now)
        if kept is not None:
            return kept
        payload = _empty_payload(detail, reason="no_market")
        entry["failure"] = payload
        entry["failure_expires_at"] = now.timestamp() + _FAILURE_TTL_SECONDS
        return payload

    reuse_before_ts = None
    fetch_start = open_ts
    cached_candles = entry.get("candles")
    if _candles_reusable(cached_candles):
        reuse_before_ts = max(open_ts, end_ts - _CANDLE_REUSE_SECONDS)
        fetch_start = reuse_before_ts

    fresh = await fetch_kalshi_candles(
        [away_ticker, home_ticker],
        fetch_start,
        end_ts,
    )
    candles = _merge_cached_candles(
        cached_candles if _candles_reusable(cached_candles) else None,
        fresh,
        reuse_before_ts=reuse_before_ts,
    )
    payload = _build_success_payload(
        detail,
        candles,
        away_ticker=away_ticker,
        home_ticker=home_ticker,
        end_ts=end_ts,
    )
    refresh_unusable = (
        entry.get("success") is not None
        and _fresh_has_rows(fresh)
        and not _has_usable_price(fresh)
    )
    if payload is None or refresh_unusable:
        logger.info("kalshi prediction unavailable: no_prices mlb_game_pk=%s", mlb_game_pk)
        kept = _keep_cached_success(entry, now=now)
        if kept is not None:
            return kept
        empty = _empty_payload(detail, reason="no_prices")
        entry["failure"] = empty
        entry["failure_expires_at"] = now.timestamp() + _FAILURE_TTL_SECONDS
        if _candles_reusable(candles):
            entry["candles"] = candles
        else:
            entry.pop("candles", None)
        return empty

    entry["success"] = payload
    entry["success_expires_at"] = now.timestamp() + _SUCCESS_TTL_SECONDS
    entry["candles"] = candles
    entry["kickoff_ts"] = kickoff_ts
    entry.pop("failure", None)
    entry.pop("failure_expires_at", None)
    entry.pop("retry_after", None)
    return payload


async def _refresh_kalshi_prediction(detail: MlbGameDetail) -> MlbKalshiPrediction:
    mlb_game_pk = detail.mlb_game_pk
    now = _utc_now()
    entry = _cache_entry(mlb_game_pk)
    try:
        return await asyncio.wait_for(
            _load_kalshi_prediction(detail),
            timeout=KALSHI_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.info(
            "kalshi prediction unavailable: kalshi_error mlb_game_pk=%s error=%s",
            mlb_game_pk,
            exc,
        )
        cached_success = entry.get("success")
        if cached_success is not None:
            entry["retry_after"] = now.timestamp() + _FAILURE_TTL_SECONDS
            return cached_success
        payload = _empty_payload(detail, reason="kalshi_error")
        entry["failure"] = payload
        entry["failure_expires_at"] = now.timestamp() + _FAILURE_TTL_SECONDS
        return payload


async def get_kalshi_prediction(mlb_game_pk: str) -> MlbKalshiPrediction:
    detail = await get_mlb_game_detail(mlb_game_pk)
    now = _utc_now()
    if detail.status != "scheduled":
        logger.info(
            "kalshi prediction unavailable: not_pregame mlb_game_pk=%s",
            mlb_game_pk,
        )
        _evict_prediction_cache(mlb_game_pk)
        return _empty_payload(detail, reason="not_pregame")

    # Keep the frozen pregame series while Stats API still reports scheduled,
    # even after first pitch. Evicting here would drop the last success and a
    # Kalshi timeout would then return empty kalshi_error.

    entry = _cache.get(mlb_game_pk) or {}
    success = entry.get("success")
    if success is not None and entry.get("success_expires_at", 0) > now.timestamp():
        return success
    if success is not None and entry.get("retry_after", 0) > now.timestamp():
        return success
    failure = entry.get("failure")
    if (
        success is None
        and failure is not None
        and entry.get("failure_expires_at", 0) > now.timestamp()
    ):
        return failure

    async with _inflight_lock:
        task = _inflight.get(mlb_game_pk)
        if task is None or task.done():
            task = asyncio.create_task(_refresh_kalshi_prediction(detail))
            _inflight[mlb_game_pk] = task
    try:
        return await task
    finally:
        async with _inflight_lock:
            current = _inflight.get(mlb_game_pk)
            if current is task and task.done():
                _inflight.pop(mlb_game_pk, None)


