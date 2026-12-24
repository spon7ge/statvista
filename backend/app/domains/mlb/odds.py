"""MLB matchup odds from scraper snapshots, or from the odds API.

The odds API is the source when ``ODDS_PROPLINE_LEAGUES`` includes ``mlb``,
because those runs write no snapshot files.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import ODDS_PROPLINE_LEAGUES
from app.core.scraper_team_odds import load_api_team_odds
from app.domains.mlb.schemas import (
    MlbOddsBoard,
    MlbOddsBoardLine,
    MlbOddsBoardSide,
    MlbOddsBoardTotal,
    MlbOddsGame,
    MlbOddsResponse,
)
from app.domains.mlb.team_names import abbrev_from_team_name, canonical_mlb_abbrev
from app.core.odds_snapshots import (
    fetch_latest_novig_team,
    fetch_latest_pinnacle_team,
    fetch_latest_prophetx_team,
)
from app.schemas.odds import WnbaOddsGame

logger = logging.getLogger(__name__)

LA = ZoneInfo("America/Los_Angeles")
CACHE_TTL_SECONDS = 45.0

_BOOK_BOARD_ORDER = ("prophetx", "novig", "pinnacle")

# Snapshot market_type aliases → board buckets.
_MARKET_KIND = {
    "moneyline": "moneyline",
    "spread": "spread",
    "run_line": "spread",
    "total": "total",
    "total_runs": "total",
}

_cache: dict[str, Any] = {}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def _parse_start_time(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        dt = raw
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    text = str(raw).strip()
    if not text:
        return None
    normalized = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _game_date_from_start_time(start_time: Any) -> str | None:
    dt = _parse_start_time(start_time)
    if dt is None:
        return None
    return dt.astimezone(LA).date().isoformat()


def _matchup_key(row: dict[str, Any]) -> tuple[str, str, str] | None:
    away = abbrev_from_team_name(str(row.get("away_team") or ""))
    home = abbrev_from_team_name(str(row.get("home_team") or ""))
    if not away or not home:
        return None
    start = row.get("start_time")
    start_key = str(start) if start is not None else ""
    return away, home, start_key


def _spread_side_abbrev(
    row: dict[str, Any], home: str, away: str
) -> str | None:
    team = abbrev_from_team_name(str(row.get("team") or ""))
    if team:
        return team
    side = str(row.get("side") or "").lower()
    if side == "home":
        return home
    if side == "away":
        return away
    return None


def _int_price(raw: Any) -> int | None:
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        try:
            return int(float(raw))
        except (TypeError, ValueError):
            return None


def normalize_team_odds_rows(
    rows: list[dict[str, Any]],
    *,
    sportsbook: str,
) -> list[MlbOddsGame]:
    """Collapse team snapshot rows into one game with favorite spread + total."""
    by_matchup: dict[tuple[str, str, str], dict[str, Any]] = {}

    for row in rows:
        key = _matchup_key(row)
        if key is None:
            continue
        away, home, _start_key = key
        bucket = by_matchup.setdefault(
            key,
            {
                "home_abbrev": home,
                "away_abbrev": away,
                "game_date": _game_date_from_start_time(row.get("start_time")),
                "spreads": [],
                "totals": [],
                "moneylines": [],
                "board_spreads": [],
                "board_totals": [],
            },
        )

        market = _MARKET_KIND.get(str(row.get("market_type") or "").lower())
        if market is None:
            continue
        price = _int_price(row.get("american_price"))
        if market == "moneyline":
            team = _spread_side_abbrev(row, home, away)
            if team and price is not None:
                bucket["moneylines"].append((team, price))
            continue

        points_raw = row.get("points")
        if points_raw is None:
            continue
        try:
            points_f = float(points_raw)
        except (TypeError, ValueError):
            continue

        # Books occasionally publish a line before (or without) a price;
        # the line alone is still worth showing, so keep it with a null price.
        if market == "spread":
            team = _spread_side_abbrev(row, home, away)
            if team:
                bucket["spreads"].append((team, points_f))
                bucket["board_spreads"].append((team, points_f, price))
        elif market == "total":
            bucket["totals"].append(points_f)
            side = str(row.get("side") or "").lower()
            if side in {"over", "under"}:
                bucket["board_totals"].append((side, points_f, price))

    games: list[MlbOddsGame] = []
    for bucket in by_matchup.values():
        spread_team: str | None = None
        spread_line: float | None = None
        spreads: list[tuple[str, float]] = bucket["spreads"]
        if spreads:
            favorites = [(t, ln) for t, ln in spreads if ln < 0]
            pick = favorites[0] if favorites else spreads[0]
            spread_team, spread_line = pick[0], pick[1]

        total: float | None = None
        if bucket["totals"]:
            total = bucket["totals"][0]

        if spread_line is None and total is None:
            continue

        moneylines: list[tuple[str, int]] = bucket["moneylines"]
        board_spreads: list[tuple[str, float, int | None]] = bucket["board_spreads"]
        board_totals: list[tuple[str, float, int | None]] = bucket["board_totals"]
        away_moneyline = next(
            (price for team, price in moneylines if team == bucket["away_abbrev"]),
            None,
        )
        home_moneyline = next(
            (price for team, price in moneylines if team == bucket["home_abbrev"]),
            None,
        )
        away_spread = next(
            (
                MlbOddsBoardLine(line=line, price=price)
                for team, line, price in board_spreads
                if team == bucket["away_abbrev"]
            ),
            None,
        )
        home_spread = next(
            (
                MlbOddsBoardLine(line=line, price=price)
                for team, line, price in board_spreads
                if team == bucket["home_abbrev"]
            ),
            None,
        )
        away_total = next(
            (
                MlbOddsBoardTotal(side="over", line=line, price=price)
                for side, line, price in board_totals
                if side == "over"
            ),
            None,
        )
        home_total = next(
            (
                MlbOddsBoardTotal(side="under", line=line, price=price)
                for side, line, price in board_totals
                if side == "under"
            ),
            None,
        )
        board = None
        if any(
            value is not None
            for value in (
                away_moneyline,
                home_moneyline,
                away_spread,
                home_spread,
                away_total,
                home_total,
            )
        ):
            board = MlbOddsBoard(
                away=MlbOddsBoardSide(
                    moneyline=away_moneyline,
                    spread=away_spread,
                    total=away_total,
                ),
                home=MlbOddsBoardSide(
                    moneyline=home_moneyline,
                    spread=home_spread,
                    total=home_total,
                ),
            )

        games.append(
            MlbOddsGame(
                home_abbrev=bucket["home_abbrev"],
                away_abbrev=bucket["away_abbrev"],
                spread_team_abbrev=spread_team,
                spread_line=spread_line,
                total=total,
                game_date=bucket.get("game_date"),
                sportsbook=sportsbook,
                board=board,
            )
        )

    games.sort(key=lambda g: (g.game_date or "", g.home_abbrev, g.away_abbrev))
    return games


def normalize_pinnacle_team_rows(rows: list[dict[str, Any]]) -> list[MlbOddsGame]:
    """Collapse Pinnacle team snapshot rows into one game with favorite spread + total."""
    return normalize_team_odds_rows(rows, sportsbook="pinnacle")


def _team_merge_key(game: MlbOddsGame) -> tuple[str, str]:
    away = canonical_mlb_abbrev(game.away_abbrev) or game.away_abbrev
    home = canonical_mlb_abbrev(game.home_abbrev) or game.home_abbrev
    return (away, home)


def _canonicalize_game(game: MlbOddsGame) -> MlbOddsGame:
    """Normalize tricode aliases so snapshot and scoreboard keys align."""
    data = game.model_dump()
    data["away_abbrev"] = canonical_mlb_abbrev(game.away_abbrev) or game.away_abbrev
    data["home_abbrev"] = canonical_mlb_abbrev(game.home_abbrev) or game.home_abbrev
    if game.spread_team_abbrev:
        data["spread_team_abbrev"] = (
            canonical_mlb_abbrev(game.spread_team_abbrev) or game.spread_team_abbrev
        )
    return MlbOddsGame.model_validate(data)


def _has_markets(game: MlbOddsGame) -> bool:
    return game.spread_line is not None or game.total is not None


def merge_odds_by_priority(*sources: list[MlbOddsGame]) -> list[MlbOddsGame]:
    """Prefer earlier source lists per matchup when that game has markets."""
    merged_by_team: dict[tuple[str, str], MlbOddsGame] = {}
    for source in sources:
        for game in source:
            game = _canonicalize_game(game)
            if not _has_markets(game):
                continue
            key = _team_merge_key(game)
            if key not in merged_by_team:
                merged_by_team[key] = game

    games = list(merged_by_team.values())
    games.sort(key=lambda g: (g.game_date or "", g.home_abbrev, g.away_abbrev))
    return games


def collect_book_boards(*sources: list[MlbOddsGame]) -> list[MlbOddsGame]:
    """All FG team games that have markets, ordered for Preview display."""
    order_index = {book: i for i, book in enumerate(_BOOK_BOARD_ORDER)}
    out: list[MlbOddsGame] = []
    seen: set[tuple[str, str, str, str | None]] = set()
    for source in sources:
        for game in source:
            game = _canonicalize_game(game)
            if not _has_markets(game):
                continue
            book = (game.sportsbook or "").lower()
            key = (book, *_team_merge_key(game), game.game_date)
            if key in seen:
                continue
            seen.add(key)
            out.append(game)
    out.sort(
        key=lambda g: (
            order_index.get((g.sportsbook or "").lower(), 99),
            g.game_date or "",
            g.home_abbrev,
            g.away_abbrev,
        )
    )
    return out


def _response_sportsbook(games: list[MlbOddsGame]) -> str:
    for book in ("pinnacle", "prophetx", "novig", "fanduel", "draftkings"):
        if any(g.sportsbook == book for g in games):
            return book
    if games and games[0].sportsbook:
        return games[0].sportsbook
    return "fanduel"


def _mlb_game_from_api(game: WnbaOddsGame) -> MlbOddsGame:
    data = game.model_dump()
    data.pop("away_moneyline", None)
    data.pop("home_moneyline", None)
    return MlbOddsGame.model_validate(data)


def load_scraper_team_odds() -> list[MlbOddsGame]:
    """Pinnacle, ProphetX, and Novig boards from the snapshot files."""
    pin_rows = fetch_latest_pinnacle_team("mlb")
    pin_games = normalize_pinnacle_team_rows(pin_rows)
    px_rows = fetch_latest_prophetx_team("mlb")
    px_games = normalize_team_odds_rows(px_rows, sportsbook="prophetx")
    novig_rows = fetch_latest_novig_team("mlb")
    novig_games = normalize_team_odds_rows(novig_rows, sportsbook="novig")
    return collect_book_boards(px_games, novig_games, pin_games)


async def get_today_odds() -> MlbOddsResponse:
    now = time.monotonic()
    cached = _cache.get("response")
    expires_at = float(_cache.get("expires_at") or 0)
    if cached is not None and now < expires_at:
        return cached

    try:
        if "mlb" in ODDS_PROPLINE_LEAGUES:
            book_boards = [
                _mlb_game_from_api(game)
                for game in await asyncio.to_thread(load_api_team_odds, "mlb")
            ]
            games = book_boards
        else:
            pin_rows = fetch_latest_pinnacle_team("mlb")
            pin_games = normalize_pinnacle_team_rows(pin_rows)
            px_rows = fetch_latest_prophetx_team("mlb")
            px_games = normalize_team_odds_rows(px_rows, sportsbook="prophetx")
            novig_rows = fetch_latest_novig_team("mlb")
            novig_games = normalize_team_odds_rows(novig_rows, sportsbook="novig")
            games = merge_odds_by_priority(pin_games, px_games, novig_games)
            book_boards = load_scraper_team_odds()

        response = MlbOddsResponse(
            as_of=_utcnow_iso(),
            sportsbook=_response_sportsbook(games) if games else "",
            games=games,
            book_boards=book_boards,
            error=None,
        )
        _cache["response"] = response
        _cache["expires_at"] = now + CACHE_TTL_SECONDS
        return response
    except Exception as exc:
        logger.warning("MLB matchup odds unavailable: %s", exc)
        if cached is not None:
            return MlbOddsResponse(
                as_of=cached.as_of,
                sportsbook=cached.sportsbook,
                games=cached.games,
                book_boards=cached.book_boards,
                error=str(exc),
            )
        return MlbOddsResponse(
            as_of=_utcnow_iso(),
            games=[],
            book_boards=[],
            error=str(exc),
        )
