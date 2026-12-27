"""Build a simulation setup and odds quotes from existing NBA readers."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import ODDS_PROPLINE_LEAGUES, SIMULATION_GAME_BETS
from app.core.odds_api import get_boards
from app.core.scraper_team_odds import nba_abbrev
from app.domains.betting.basketball_advanced_stats import canonical_nba_abbrev
from app.domains.betting.player_match_keys import lookup_keys, match_player_key
from app.domains.nba.game_detail import get_game_detail
from app.domains.nba.game_players import get_nba_game_players
from app.domains.nba.odds import get_today_odds
from app.domains.nba.odds_lines import get_nba_odds_lines
from app.domains.nba.prop_board import PRIZEPICKS_AMERICAN, get_nba_prop_board
from app.domains.nba.simulation.engine import GameSetup, PlayerSetup, ScoreTarget
from app.domains.nba.simulation.freshness import apply_data_freshness
from app.domains.nba.simulation.lineups import match_roster_key, matched_side, saved_lineup
from app.domains.nba.simulation.service import (
    SimulationError,
    allocate_minutes,
    default_rotation,
    engine_info,
    is_out,
    load_engine,
    visitor_engine_info,
)

logger = logging.getLogger(__name__)
ET = ZoneInfo("America/New_York")
_DFS_BOOKS = ("prizepicks", "underdog")
_MINUTES_CACHE: dict[str, dict[str, float]] = {}


def _canon(abbrev: str | None) -> str:
    mapped = nba_abbrev(abbrev) or str(abbrev or "")
    return canonical_nba_abbrev(mapped)


def slate_et_date(detail) -> str | None:
    """Eastern slate date. ESPN game_date is the UTC calendar day of tip-off."""
    return _et_date(getattr(detail, "kickoff", None)) or _et_date(
        getattr(detail, "game_date", None)
    )


def _et_date(raw: str | None) -> str | None:
    if not raw:
        return None
    text = str(raw).strip()
    if len(text) >= 10 and text[4] == "-" and "T" not in text[:11]:
        return text[:10]
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text[:10] if len(text) >= 10 else None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ET)
    return stamp.astimezone(ET).date().isoformat()


def apply_rotowire_lineup(
    rows: list[dict[str, Any]],
    side: dict[str, Any],
    *,
    event_id: str,
) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    roster_keys = {row["key"] for row in rows}
    matched = matched_side(side, roster_keys, event_id=event_id)
    starters = set(matched["starters"])
    outs = set(matched["out"])
    questionable = set(matched["questionable"])
    listed = starters | outs | questionable
    gtd_keys: set[str] = set()
    used: set[str] = set()
    for item in side.get("starters") or []:
        key = match_roster_key(str(item.get("name") or ""), roster_keys, used)
        if key is None:
            continue
        used.add(key)
        if item.get("gtd"):
            gtd_keys.add(key)
    packed_rows = []
    for row in rows:
        packed = dict(row)
        packed["starter"] = row["key"] in starters
        packed["gtd"] = row["key"] in questionable or row["key"] in gtd_keys
        if row["key"] in outs:
            packed["injury_status"] = "Out"
        elif row["key"] in listed and is_out(packed.get("injury_status")):
            packed["injury_status"] = None
        packed_rows.append(packed)
    return packed_rows, matched


async def load_setup_payload(
    espn_event_id: str,
    lineup: dict[str, Any] | None = None,
    *,
    contact_engine: bool = True,
    allow_started: bool = False,
) -> dict[str, Any]:
    detail = await _scheduled_game(espn_event_id, allow_started=allow_started)
    players = await get_nba_game_players(espn_event_id)
    away_rows = _side_rows(detail, players.away.players, "away")
    home_rows = _side_rows(detail, players.home.players, "home")
    resolved = lineup if lineup is not None else saved_lineup(espn_event_id)
    matched = None
    if resolved is not None:
        away_rows, away_matched = apply_rotowire_lineup(
            away_rows, resolved.get("away") or {}, event_id=espn_event_id
        )
        home_rows, home_matched = apply_rotowire_lineup(
            home_rows, resolved.get("home") or {}, event_id=espn_event_id
        )
        matched = {"away": away_matched, "home": home_matched}
    odds = await _game_odds(detail)
    market = _market_from_odds(odds, detail)
    away_rot = default_rotation(away_rows)
    home_rot = default_rotation(home_rows)
    if contact_engine:
        away_rot, home_rot = await asyncio.to_thread(
            _engine_minutes,
            espn_event_id,
            detail,
            away_rot,
            home_rot,
            market,
        )
    info = visitor_engine_info() if not contact_engine else engine_info()
    return {
        "espn_event_id": espn_event_id,
        "status": detail.status,
        "start_time_et": detail.kickoff,
        "game_date": slate_et_date(detail),
        "away": {
            "abbrev": detail.away.abbrev,
            "name": detail.away.name,
            "players": [_public_player(row) for row in away_rot],
        },
        "home": {
            "abbrev": detail.home.abbrev,
            "name": detail.home.name,
            "players": [_public_player(row) for row in home_rot],
        },
        "market_margin": market["margin"],
        "market_total": market["total"],
        "books": odds["books"],
        "engine": await apply_data_freshness(
            info if not contact_engine else await asyncio.to_thread(engine_info)
        ),
        "_away_rows": away_rot,
        "_home_rows": home_rot,
        "_detail": detail,
        "_odds": odds,
        "_lineup_token": _lineup_token(away_rows, home_rows),
        "_matched_lineup": matched,
        "_rotowire_lineup": resolved,
    }


def resolve_score_mode(
    engine,
    score_mode: str | None,
    score: dict[str, float] | None,
) -> str:
    if score_mode is None:
        if score is not None:
            mode = "custom"
        elif engine is not None and getattr(engine, "uses_market_lines", False):
            mode = "vegas"
        else:
            mode = "model"
    else:
        mode = score_mode
    if mode == "custom" and score is None:
        raise SimulationError("Custom needs a margin and total", status_code=422)
    if mode != "custom" and score is not None:
        raise SimulationError("A score can only be sent with custom", status_code=422)
    if mode not in {"vegas", "model", "custom"}:
        raise SimulationError("Unknown score mode", status_code=422)
    return mode


def validate_starters(
    payload: dict[str, Any],
    starters: dict[str, list[str]] | None,
    minutes: dict[str, float],
) -> None:
    if not starters:
        return
    for side, keys in starters.items():
        rows = payload["_away_rows"] if side == "away" else payload["_home_rows"]
        by_key = {row["key"]: row for row in rows}
        if len(keys) != 5 or len(set(keys)) != 5:
            raise SimulationError("Each team needs five different starters", status_code=422)
        for key in keys:
            row = by_key.get(key)
            if row is None:
                raise SimulationError("Starters must come from that team", status_code=422)
            if is_out(row.get("injury_status")):
                raise SimulationError("A starter cannot be out", status_code=422)
            played = float(minutes[key]) if key in minutes else float(row.get("default_minutes") or 0)
            if played <= 0:
                raise SimulationError("A starter cannot play 0 minutes", status_code=422)


async def build_run_setup(
    espn_event_id: str,
    minutes: dict[str, float],
    score: dict[str, float] | None,
    score_mode: str | None = None,
    starters: dict[str, list[str]] | None = None,
    lineup: dict[str, Any] | None = None,
    contact_engine: bool = True,
    allow_started: bool = False,
) -> tuple[GameSetup, dict[str, Any]]:
    payload = await load_setup_payload(
        espn_event_id, lineup, contact_engine=contact_engine, allow_started=allow_started
    )
    engine = load_engine()
    mode = resolve_score_mode(engine, score_mode, score)
    validate_starters(payload, starters, minutes)
    uses_engine_minutes = bool(engine and getattr(engine, "uses_market_lines", False))
    locked = dict(minutes)
    if uses_engine_minutes:
        away = {
            row["key"]: float(locked.get(row["key"], row.get("minutes") or 0))
            for row in payload["_away_rows"]
        }
        home = {
            row["key"]: float(locked.get(row["key"], row.get("minutes") or 0))
            for row in payload["_home_rows"]
        }
        unknown = set(minutes) - {row["key"] for row in payload["_away_rows"] + payload["_home_rows"]}
        if unknown:
            raise SimulationError(f"unknown player: {sorted(unknown)[0]}", status_code=422)
        for key, value in locked.items():
            if value < 0 or value > 48:
                raise SimulationError("minutes must be between 0 and 48", status_code=422)
    else:
        away = allocate_minutes(payload["_away_rows"], _side_locks(minutes, payload["_away_rows"]))
        home = allocate_minutes(payload["_home_rows"], _side_locks(minutes, payload["_home_rows"]))
        unknown = set(minutes) - {row["key"] for row in payload["_away_rows"] + payload["_home_rows"]}
        if unknown:
            raise SimulationError(f"unknown player: {sorted(unknown)[0]}", status_code=422)
        locked = {}
    players: list[PlayerSetup] = []
    for side, rows, allocated in (
        ("away", payload["_away_rows"], away),
        ("home", payload["_home_rows"], home),
    ):
        chosen = None if not starters or side not in starters else set(starters[side])
        for row in rows:
            ruled_out = is_out(row.get("injury_status")) or (
                row["key"] in minutes and float(minutes[row["key"]]) <= 0
            )
            if not uses_engine_minutes and float(allocated.get(row["key"], 0)) <= 0:
                ruled_out = True
            starter = bool(row.get("starter")) if chosen is None else row["key"] in chosen
            players.append(
                PlayerSetup(
                    key=row["key"],
                    name=row["name"],
                    position=row.get("position"),
                    starter=starter,
                    minutes=float(allocated.get(row["key"], 0)),
                    team=side,  # type: ignore[arg-type]
                    season_minutes=float(row.get("season_minutes") or row.get("recent_minutes") or 1),
                    season=row["season"],
                    out=ruled_out,
                    gtd=bool(row.get("gtd")),
                    injury_status=row.get("injury_status"),
                )
            )
    target = None
    if mode == "custom" and score is not None:
        target = ScoreTarget(home_margin=float(score["home_margin"]), total=float(score["total"]))
    market_margin = payload.get("market_margin")
    market_total = payload.get("market_total")
    if mode == "model":
        market_margin = None
        market_total = None
    setup = GameSetup(
        event_id=espn_event_id,
        away_abbrev=_canon(payload["away"]["abbrev"]),
        home_abbrev=_canon(payload["home"]["abbrev"]),
        players=tuple(players),
        score_target=target,
        game_date=payload.get("game_date"),
        market_margin=market_margin,
        market_total=market_total,
        locked_minutes=locked if uses_engine_minutes else {},
        score_mode=mode,  # type: ignore[arg-type]
    )
    return setup, payload


async def quotes_for_book(
    payload: dict[str, Any],
    book: str,
    *,
    score_targeted: bool,
) -> dict[str, Any]:
    book_name = book.strip().lower()
    stale_books = _stale_books()
    stale = book_name in stale_books
    quotes: list[dict[str, Any]] = []
    same_line: dict[tuple, list[dict[str, Any]]] = {}
    props_unavailable = False
    if not stale:
        if SIMULATION_GAME_BETS:
            quotes.extend(_game_line_quotes(payload, book_name, score_targeted))
        prop_quotes, prop_same, props_unavailable = await _prop_quotes(
            payload, book_name
        )
        quotes.extend(prop_quotes)
        same_line.update(prop_same)
        if SIMULATION_GAME_BETS:
            same_line.update(_game_same_line(payload, score_targeted))
    return {
        "quotes": quotes,
        "books_same_line": same_line,
        "stale_books": stale_books,
        "stale": stale,
        "props_unavailable": props_unavailable,
        "odds_as_of": payload["_odds"].get("as_of"),
    }


async def _scheduled_game(espn_event_id: str, *, allow_started: bool = False):
    try:
        detail = await get_game_detail(espn_event_id)
    except LookupError as exc:
        raise SimulationError("Game not found", status_code=404) from exc
    if detail.status != "scheduled" and not (
        allow_started and detail.status in {"live", "halftime", "final"}
    ):
        raise SimulationError("Game has started", status_code=409)
    return detail


def _side_rows(detail, roster, side: str) -> list[dict[str, Any]]:
    starters = []
    block = detail.projected_starters
    if block is not None:
        starters = block.away if side == "away" else block.home
    starter_keys = _starter_keys(starters, {row.player_key for row in roster})
    for starter in starters:
        if starter not in starter_keys.values():
            logger.warning(
                "projected starter %s did not match the %s roster",
                starter.name,
                side,
            )
    rows = []
    for player in roster:
        season = player.season
        recent = None
        if player.l10 and player.l10.min is not None:
            recent = player.l10.min
        elif season and season.min is not None:
            recent = season.min
        starter = starter_keys.get(player.player_key)
        rows.append(
            {
                "key": player.player_key,
                "name": player.name,
                "position": player.position,
                "starter": starter is not None,
                "gtd": bool(starter.gtd) if starter is not None else False,
                "injury_status": player.injury_status,
                "recent_minutes": float(recent or 0),
                "season_minutes": float(season.min) if season and season.min else float(recent or 1),
                "season": {
                    "points": float(season.pts) if season and season.pts is not None else 0.0,
                    "rebounds": float(season.reb) if season and season.reb is not None else 0.0,
                    "assists": float(season.ast) if season and season.ast is not None else 0.0,
                    "threes": float(season.fg3m) if season and season.fg3m is not None else 0.0,
                },
                "pts": None if not season or season.pts is None else float(season.pts),
                "reb": None if not season or season.reb is None else float(season.reb),
                "ast": None if not season or season.ast is None else float(season.ast),
            }
        )
    return rows


def _engine_minutes(event_id, detail, away_rows, home_rows, market):
    engine = load_engine()
    if engine is None or not hasattr(engine, "default_minutes"):
        return away_rows, home_rows
    cache_key = f"{event_id}:{_lineup_token(away_rows, home_rows)}:{getattr(engine, 'data_date', '')}"
    cached = _MINUTES_CACHE.get(cache_key)
    if cached is None:
        players = []
        for side, rows in (("away", away_rows), ("home", home_rows)):
            for row in rows:
                players.append(
                    PlayerSetup(
                        key=row["key"],
                        name=row["name"],
                        position=row.get("position"),
                        starter=bool(row.get("starter")),
                        minutes=float(row.get("minutes") or 0),
                        team=side,  # type: ignore[arg-type]
                        season_minutes=float(row.get("season_minutes") or 1),
                        season=row["season"],
                        out=is_out(row.get("injury_status")),
                        gtd=bool(row.get("gtd")),
                        injury_status=row.get("injury_status"),
                    )
                )
        setup = GameSetup(
            event_id=event_id,
            away_abbrev=_canon(detail.away.abbrev),
            home_abbrev=_canon(detail.home.abbrev),
            players=tuple(players),
            game_date=slate_et_date(detail),
            market_margin=market.get("margin"),
            market_total=market.get("total"),
        )
        try:
            cached = engine.default_minutes(setup)
        except Exception:
            logger.warning("engine default minutes unavailable for %s", event_id)
            return away_rows, home_rows
        if cached:
            _MINUTES_CACHE[cache_key] = cached
    if not cached:
        return away_rows, home_rows
    return _overlay_minutes(away_rows, cached), _overlay_minutes(home_rows, cached)


def _overlay_minutes(rows: list[dict[str, Any]], minutes: dict[str, float]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        packed = dict(row)
        if row["key"] in minutes and not is_out(row.get("injury_status")):
            value = float(minutes[row["key"]])
            packed["minutes"] = value
            packed["default_minutes"] = value
            packed["in_rotation"] = value > 0
        out.append(packed)
    return out


def _public_player(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "key": row["key"],
        "name": row["name"],
        "position": row.get("position"),
        "starter": row.get("starter"),
        "gtd": row.get("gtd"),
        "injury_status": row.get("injury_status"),
        "default_minutes": row.get("default_minutes"),
        "in_rotation": row.get("in_rotation"),
        "pts": row.get("pts"),
        "reb": row.get("reb"),
        "ast": row.get("ast"),
    }


def _lineup_token(away: list[dict], home: list[dict]) -> str:
    parts = []
    for row in away + home:
        parts.append(
            f"{row['key']}:{int(bool(row.get('starter')))}:{row.get('injury_status') or ''}:{row.get('recent_minutes')}"
        )
    return "|".join(parts)


def _starter_keys(starters, roster_keys: set[str]) -> dict[str, Any]:
    """Map a projected starter onto the roster, including Jr. and similar suffixes."""
    found: dict[str, Any] = {}
    used: set[str] = set()
    for starter in starters:
        for key in lookup_keys(starter.name):
            if key in roster_keys and key not in used:
                found[key] = starter
                used.add(key)
                break
            matches = [
                roster_key
                for roster_key in roster_keys
                if roster_key not in used and key in lookup_keys(roster_key)
            ]
            if len(matches) == 1:
                found[matches[0]] = starter
                used.add(matches[0])
                break
    return found


def _side_locks(minutes: dict[str, float], rows: list[dict[str, Any]]) -> dict[str, float]:
    keys = {row["key"] for row in rows}
    return {key: float(value) for key, value in minutes.items() if key in keys}


async def _game_odds(detail) -> dict[str, Any]:
    game_date = slate_et_date(detail)
    today = datetime.now(ET).date().isoformat()
    books: dict[str, dict[str, Any]] = {}
    as_of = None
    if game_date == today or game_date is None:
        odds = await get_today_odds()
        as_of = odds.as_of
        boards = odds.book_boards or odds.games
        for game in boards:
            if not _same_game(game, detail, game_date):
                continue
            book = (game.sportsbook or "").strip().lower()
            if not book:
                continue
            books[book] = _board_payload(game)
    if game_date and game_date != today:
        lines = get_nba_odds_lines(game_date, detail.away.abbrev, detail.home.abbrev)
        for book in lines.books:
            name = book.sportsbook.strip().lower()
            if book.latest is None:
                continue
            books[name] = _latest_payload(book)
            as_of = as_of or book.latest_at
    elif not books:
        # PropLine can already hold a later tip for the same pair; date still has to match.
        odds = await get_today_odds()
        as_of = odds.as_of
        for game in odds.book_boards or odds.games:
            if _same_game(game, detail, game_date):
                book = (game.sportsbook or "").strip().lower()
                if book:
                    books[book] = _board_payload(game)
    names = sorted(books)
    for dfs_book in _DFS_BOOKS:
        try:
            board = await get_nba_prop_board(dfs_book, game_id=detail.espn_event_id)
            if board.rows and dfs_book not in names:
                names.append(dfs_book)
        except Exception:
            logger.warning("%s board unavailable for %s", dfs_book, detail.espn_event_id)
    return {"books": names, "by_book": books, "as_of": as_of, "game_date": game_date}


def _same_game(game, detail, game_date: str | None) -> bool:
    away = _canon(game.away_abbrev)
    home = _canon(game.home_abbrev)
    if away != _canon(detail.away.abbrev) or home != _canon(detail.home.abbrev):
        return False
    odds_date = _et_date(game.game_date)
    if game_date and odds_date and odds_date != game_date:
        return False
    return True


def _board_payload(game) -> dict[str, Any]:
    board = game.board
    return {
        "away_spread": None if not board or not board.away.spread else board.away.spread.line,
        "home_spread": None if not board or not board.home.spread else board.home.spread.line,
        "away_spread_price": None if not board or not board.away.spread else board.away.spread.price,
        "home_spread_price": None if not board or not board.home.spread else board.home.spread.price,
        "total": None if not board or not board.away.total else board.away.total.line,
        "over_price": None if not board or not board.away.total else board.away.total.price,
        "under_price": None if not board or not board.home.total else board.home.total.price,
        "away_ml": None if not board else board.away.moneyline,
        "home_ml": None if not board else board.home.moneyline,
        "spread_team": game.spread_team_abbrev,
        "spread_line": game.spread_line,
        "game_total": game.total,
    }


def _latest_payload(book) -> dict[str, Any]:
    board = book.latest
    dummy = type("G", (), {"board": board, "spread_team_abbrev": None, "spread_line": None, "total": None})
    payload = _board_payload(dummy)
    if board and board.home.spread:
        payload["home_spread"] = board.home.spread.line
        payload["home_spread_price"] = board.home.spread.price
    if board and board.away.spread:
        payload["away_spread"] = board.away.spread.line
        payload["away_spread_price"] = board.away.spread.price
    return payload


def _market_from_odds(odds: dict[str, Any], detail) -> dict[str, float | None]:
    preferred = ["draftkings", "fanduel", "pinnacle", *odds["by_book"].keys()]
    partial = {"margin": None, "total": None}
    for book in preferred:
        row = odds["by_book"].get(book)
        if not row:
            continue
        margin = None
        if row.get("home_spread") is not None:
            margin = -float(row["home_spread"])
        total = row.get("total") if row.get("total") is not None else row.get("game_total")
        packed = {
            "margin": margin,
            "total": None if total is None else float(total),
        }
        if packed["margin"] is not None and packed["total"] is not None:
            return packed
        if partial["margin"] is None and partial["total"] is None:
            if packed["margin"] is not None or packed["total"] is not None:
                partial = packed
    return partial


def _game_line_quotes(payload, book, score_targeted) -> list[dict[str, Any]]:
    if score_targeted or book in _DFS_BOOKS:
        return []
    row = payload["_odds"]["by_book"].get(book)
    if not row:
        return []
    quotes = []
    if row.get("home_spread") is not None and isinstance(row.get("home_spread_price"), int):
        quotes.append(
            {
                "kind": "spread",
                "side": "home",
                "line": -float(row["home_spread"]),
                "book_line": float(row["home_spread"]),
                "american": row["home_spread_price"],
                "book": book,
            }
        )
    if row.get("away_spread") is not None and isinstance(row.get("away_spread_price"), int):
        quotes.append(
            {
                "kind": "spread",
                "side": "away",
                "line": -float(row["away_spread"]),
                "book_line": float(row["away_spread"]),
                "american": row["away_spread_price"],
                "book": book,
            }
        )
    if row.get("total") is not None and isinstance(row.get("over_price"), int):
        quotes.append(
            {
                "kind": "total",
                "side": "over",
                "line": float(row["total"]),
                "american": row["over_price"],
                "book": book,
            }
        )
    if row.get("total") is not None and isinstance(row.get("under_price"), int):
        quotes.append(
            {
                "kind": "total",
                "side": "under",
                "line": float(row["total"]),
                "american": row["under_price"],
                "book": book,
            }
        )
    if isinstance(row.get("home_ml"), int):
        quotes.append(
            {
                "kind": "moneyline",
                "side": "home",
                "line": 0,
                "american": row["home_ml"],
                "book": book,
            }
        )
    if isinstance(row.get("away_ml"), int):
        quotes.append(
            {
                "kind": "moneyline",
                "side": "away",
                "line": 0,
                "american": row["away_ml"],
                "book": book,
            }
        )
    return quotes


def _game_same_line(payload, score_targeted) -> dict[tuple, list[dict[str, Any]]]:
    if score_targeted:
        return {}
    grouped: dict[tuple, list[dict[str, Any]]] = {}
    for book, row in payload["_odds"]["by_book"].items():
        for quote in _game_line_quotes({"_odds": {"by_book": {book: row}}}, book, False):
            key = (quote["kind"], quote["side"], float(quote["line"]))
            grouped.setdefault(key, []).append(
                {"book": book, "american": quote["american"], "line": quote["line"]}
            )
    return grouped


async def _prop_quotes(payload, book) -> tuple[list[dict[str, Any]], dict, bool]:
    board = await get_nba_prop_board(book, game_id=payload["espn_event_id"])
    quotes = []
    same: dict[tuple, list[dict[str, Any]]] = {}
    for row in board.rows:
        american = row.anchor.american
        if book == "prizepicks" and american is None:
            american = PRIZEPICKS_AMERICAN
        if not isinstance(american, int) or not row.player_key:
            continue
        quote = {
            "kind": "prop",
            "player_key": row.player_key,
            "player_name": row.player_name,
            "stat": row.stat,
            "side": row.side,
            "line": row.line,
            "american": american,
            "book": book,
        }
        quotes.append(quote)
        key = (row.player_key, row.stat, row.side, float(row.line))
        bucket = []
        for chip in [row.anchor, *row.books]:
            price = chip.american
            if chip.book == "prizepicks" and price is None:
                price = PRIZEPICKS_AMERICAN
            if not isinstance(price, int):
                continue
            chip_line = chip.line if chip.line is not None else row.line
            bucket.append({"book": chip.book, "american": price, "line": chip_line})
        same[key] = bucket
    return quotes, same, len(board.rows) == 0


def _stale_books() -> set[str]:
    if "nba" not in ODDS_PROPLINE_LEAGUES:
        return set()
    stale: set[str] = set()
    for kind in ("prop", "game"):
        for board in get_boards("nba", kind):
            book = str(board.get("book") or "").strip().lower()
            if not book or not board.get("stale"):
                continue
            # Simulations price DFS books from props only. A leftover game
            # board from the old scrapers must not hide a fresh prop board.
            if kind == "game" and book in _DFS_BOOKS:
                continue
            stale.add(book)
    return stale


def lineup_changed(
    payload: dict[str, Any],
    minutes: dict[str, float],
    setup: GameSetup | None = None,
) -> bool:
    defaults = {}
    away_rows = payload.get("_away_rows") or (payload.get("away") or {}).get("players") or []
    home_rows = payload.get("_home_rows") or (payload.get("home") or {}).get("players") or []
    for row in away_rows + home_rows:
        defaults[row["key"]] = float(row.get("default_minutes") or 0)
    for key, value in minutes.items():
        if abs(float(value) - defaults.get(key, 0)) > 0.05:
            return True
    if setup is not None:
        for side, rows in (("away", payload["_away_rows"]), ("home", payload["_home_rows"])):
            projected = {row["key"] for row in rows if row.get("starter")}
            actual = {
                player.key
                for player in setup.players
                if player.team == side and player.starter
            }
            if projected != actual:
                return True
    return False


def out_keys(setup: GameSetup) -> set[str]:
    return {player.key for player in setup.players if player.out}
