"""Fill odds boards from PropLine instead of the book scrapers.

One request returns every upcoming game in a league, with team lines and
player props from every book. The quotes go through the same ``publish`` call
the scrapers use, so Postgres, Redis, the odds API, and the pages do not
change.

``ODDS_PROPLINE_LEAGUES`` names the leagues that read from here. It is empty by
default, which leaves the scrapers in charge.

Usage:
  PROPLINE_API_KEY=... python -m src.odds.propline --league nba
  PROPLINE_API_KEY=... python -m src.odds.propline --league nba --dry-run
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import requests

from src.odds.normalize.mappers import _american, _datetime, _decimal, _text
from src.odds.normalize.schema import NormalizedQuote

logger = logging.getLogger(__name__)

BASE_URL = "https://api.prop-line.com/v1"
_TIMEOUT_SECONDS = 60
_ATTEMPTS = 3

# PropLine lists games months out, and some entries carry a wrong date.
_HORIZON = timedelta(days=7)

# PropLine book key -> the book token this repo stores. ``polymarket_us`` is the
# Polymarket feed with player props; ``polymarket`` only has game lines.
_BOOKS = {
    "draftkings": "draftkings",
    "fanduel": "fanduel",
    "pinnacle": "pinnacle",
    "prizepicks": "prizepicks",
    "underdog": "underdog",
    "novig": "novig",
    "prophetx": "prophetx",
    "kalshi": "kalshi",
    "polymarket_us": "polymarket",
    "bovada": "bovada",
    "hardrock": "hardrock",
    "fanatics": "fanatics",
    "betmgm": "betmgm",
    "betrivers": "betrivers",
    "thescorebet": "thescore",
    "fliff": "fliff",
    "bet365": "bet365",
}
_PRICING = {
    "prizepicks": "pickem",
    "underdog": "dfs_multiplier",
    "novig": "exchange",
    "prophetx": "exchange",
    "kalshi": "probability",
    "polymarket": "probability",
}
_NO_TEAM_LINES = frozenset({"prizepicks", "underdog", "bet365"})
_GAME_MARKETS = {"h2h": "moneyline", "spreads": "spread", "totals": "total"}

# Bovada lists touchdown scorers as "AJ Dillon (PHI)".
_TEAM_SUFFIX = re.compile(r"\s*\([A-Z]{2,3}\)$")

# PropLine market -> (PrizePicks name, Underdog name, every other book's name).
# Each name is the one that book's scraper stores, so stat lookups keep working.
_BASKETBALL_PROPS = {
    "player_points": ("Points", "points", "points"),
    "player_rebounds": ("Rebounds", "rebounds", "rebounds"),
    "player_assists": ("Assists", "assists", "assists"),
    "player_threes": ("3-PT Made", "three_points_made", "three_pointers_made"),
    "player_points_rebounds": ("Pts+Rebs", "pts_rebs", "points_rebounds"),
    "player_points_assists": ("Pts+Asts", "pts_asts", "points_assists"),
    "player_rebounds_assists": ("Rebs+Asts", "rebs_asts", "rebounds_assists"),
    "player_points_rebounds_assists": (
        "Pts+Rebs+Asts",
        "pts_rebs_asts",
        "points_rebounds_assists",
    ),
}
# Every name here has to resolve in the backend's ``canonical_nfl_stat_key``.
_FOOTBALL_PROPS = {
    "player_pass_yds": ("Pass Yards", "passing_yards", "passing_yards"),
    "player_pass_tds": ("Pass TDs", "passing_tds", "passing_touchdowns"),
    "player_pass_attempts": ("Pass Attempts", "passing_attempts", "passing_attempts"),
    "player_pass_completions": (
        "Pass Completions",
        "passing_completions",
        "passing_completions",
    ),
    "player_pass_interceptions": ("Interceptions", "interceptions", "interceptions"),
    "player_pass_rush_yds": (
        "Pass+Rush Yards",
        "passing_rushing_yards",
        "passing_rushing_yards",
    ),
    "player_longest_completion": (
        "Longest Completion",
        "longest_completion",
        "longest_completion",
    ),
    "player_rush_yds": ("Rush Yards", "rushing_yards", "rushing_yards"),
    "player_rush_attempts": ("Rush Attempts", "rushing_attempts", "rushing_attempts"),
    "player_rush_longest": ("Longest Rush", "longest_rush", "longest_rush"),
    "player_receptions": ("Receptions", "receptions", "receptions"),
    "player_reception_yds": ("Receiving Yards", "receiving_yards", "receiving_yards"),
    "player_reception_longest": (
        "Longest Reception",
        "longest_reception",
        "longest_reception",
    ),
    "player_rush_reception_yds": (
        "Rush+Rec Yards",
        "rushing_receiving_yards",
        "rushing_receiving_yards",
    ),
    "player_anytime_td": ("Anytime TD", "anytime_td", "touchdowns"),
    "player_kicking_points": ("Kicking Points", "kicking_points", "kicking_points"),
    "player_field_goals_made": ("FG Made", "field_goals_made", "field_goals_made"),
    "player_sacks": ("Sacks", "sacks", "sacks"),
    "player_tackles_assists": ("Tackles+Assists", "tackles_assists", "tackles_assists"),
}
# Every name here has to resolve in ``canonical_stat_key_from_sharp_mlb``.
_BASEBALL_PROPS = {
    "batter_hits": ("Hits", "hits", "hits"),
    "batter_home_runs": ("Home Runs", "home_runs", "home_runs"),
    "batter_rbis": ("RBIs", "rbis", "rbis"),
    "batter_total_bases": ("Total Bases", "total_bases", "total_bases"),
    "batter_stolen_bases": ("Stolen Bases", "stolen_bases", "stolen_bases"),
    "batter_walks": ("Walks", "walks", "walks"),
    "batter_singles": ("Singles", "singles", "singles"),
    "batter_doubles": ("Doubles", "doubles", "doubles"),
    "batter_runs": ("Runs", "runs", "runs"),
    "batter_hits_runs_rbis": ("Hits+Runs+RBIs", "hits_runs_rbis", "hits_runs_rbis"),
    "batter_strikeouts": ("Hitter Strikeouts", "batter_strikeouts", "batter_strikeouts"),
    "pitcher_strikeouts": ("Pitcher Strikeouts", "strikeouts", "pitcher_strikeouts"),
    "pitcher_hits_allowed": ("Hits Allowed", "hits_allowed", "hits_allowed"),
    "pitcher_walks": ("Walks Allowed", "walks_allowed", "walks_allowed"),
    "pitcher_earned_runs": (
        "Earned Runs Allowed",
        "earned_runs_allowed",
        "earned_runs_allowed",
    ),
    "pitcher_outs": ("Pitching Outs", "pitch_outs", "pitching_outs"),
}


@dataclass(frozen=True, slots=True)
class _League:
    sport: str
    props: dict[str, tuple[str, str, str]]


LEAGUES = {
    "nba": _League("basketball_nba", _BASKETBALL_PROPS),
    "nfl": _League("football_nfl", _FOOTBALL_PROPS),
    "mlb": _League("baseball_mlb", _BASEBALL_PROPS),
    "wnba": _League("basketball_wnba", _BASKETBALL_PROPS),
}


@dataclass(frozen=True, slots=True)
class BookBoard:
    """One book's quotes and when PropLine last read that book."""

    quotes: list[NormalizedQuote]
    scraped_at: datetime


def enabled_leagues() -> frozenset[str]:
    """Leagues switched to PropLine. An unsupported name is an error, not a skip."""
    raw = os.environ.get("ODDS_PROPLINE_LEAGUES", "")
    names = {part.strip().lower() for part in raw.split(",") if part.strip()}
    unknown = sorted(names - LEAGUES.keys())
    if unknown:
        raise ValueError(
            f"ODDS_PROPLINE_LEAGUES has unsupported league(s) {unknown}; "
            f"choose from {sorted(LEAGUES)}"
        )
    return frozenset(names)


def fetch(league: str, api_key: str) -> list[dict[str, Any]]:
    """Every listed game in the league, from one request."""
    config = LEAGUES[league]
    params = {
        "markets": ",".join([*_GAME_MARKETS, *config.props]),
        "bookmakers": ",".join(_BOOKS),
    }
    for attempt in range(1, _ATTEMPTS + 1):
        try:
            response = requests.get(
                f"{BASE_URL}/sports/{config.sport}/odds",
                params=params,
                headers={"X-API-Key": api_key},
                timeout=_TIMEOUT_SECONDS,
            )
        except (requests.ConnectionError, requests.Timeout):
            if attempt == _ATTEMPTS:
                raise
        else:
            if response.status_code < 500 or attempt == _ATTEMPTS:
                response.raise_for_status()
                logger.info(
                    "propline requests used today: %s of %s",
                    response.headers.get("x-daily-used"),
                    response.headers.get("x-daily-limit"),
                )
                body = response.json()
                if not isinstance(body, list):
                    raise ValueError("PropLine response is not a list of games")
                return body
        time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def upcoming_events(events: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """Games that have not started, soonest first, one entry per matchup and day."""
    chosen: dict[tuple, tuple[datetime, dict[str, Any]]] = {}
    for event in events:
        start = _datetime(event.get("commence_time"))
        away, home = _text(event.get("away_team")), _text(event.get("home_team"))
        if start is None or not away or not home or event.get("live"):
            continue
        if not now < start <= now + _HORIZON:
            continue
        # Noon UTC to noon UTC keeps one US slate on one date.
        key = (away, home, (start - timedelta(hours=12)).date())
        kept = chosen.get(key)
        if kept is None or len(event.get("bookmakers") or []) > len(
            kept[1].get("bookmakers") or []
        ):
            chosen[key] = (start, event)
    return [event for _, event in sorted(chosen.values(), key=lambda item: item[0])]


def to_boards(
    league: str, events: list[dict[str, Any]], *, now: datetime
) -> dict[str, BookBoard]:
    """Split PropLine games into one board per book.

    A player's props come only from that player's next game. The boards key on
    player and stat, so a second game's line could otherwise replace tonight's.
    """
    config = LEAGUES[league]
    seen_at: dict[str, datetime] = {}
    for event in events:
        for block in event.get("bookmakers") or []:
            book = _BOOKS.get(block.get("key"))
            updated = _datetime(block.get("last_update"))
            if book and updated:
                seen_at[book] = max(updated, seen_at.get(book, updated))

    quotes: dict[str, list[NormalizedQuote]] = {book: [] for book in seen_at}
    next_game: dict[str, str] = {}
    for event in upcoming_events(events, now):
        for block in event.get("bookmakers") or []:
            book = _BOOKS.get(block.get("key"))
            if book is None or book not in seen_at:
                continue
            for market in block.get("markets") or []:
                if market.get("suspended_at") or market.get("period"):
                    continue
                key = market.get("key")
                if key in _GAME_MARKETS and book not in _NO_TEAM_LINES:
                    quotes[book].extend(
                        _game_quotes(league, book, event, market, scraped_at=seen_at[book])
                    )
                elif key in config.props:
                    quotes[book].extend(
                        _prop_quotes(
                            league,
                            book,
                            event,
                            market,
                            names=config.props[key],
                            next_game=next_game,
                            scraped_at=seen_at[book],
                        )
                    )
    return {
        book: BookBoard(quotes=rows, scraped_at=min(seen_at[book], now))
        for book, rows in quotes.items()
    }


def _event_fields(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "book_event_id": _text(event.get("id")),
        "start_time": _datetime(event.get("commence_time")),
        "home_team": _text(event.get("home_team")),
        "away_team": _text(event.get("away_team")),
    }


def _price_fields(book: str, outcome: dict[str, Any]) -> dict[str, Any]:
    pricing = _PRICING.get(book, "american")
    fields: dict[str, Any] = {"pricing": pricing}
    if pricing == "pickem":
        return fields
    fields["price_american"] = _american(outcome.get("price"))
    if pricing == "dfs_multiplier":
        fields["payout_multiplier"] = _decimal(outcome.get("payout_multiplier"))
    if pricing in {"exchange", "probability"}:
        fields["stake"] = _decimal(outcome.get("liquidity"))
    if pricing == "probability":
        decimal_price = _decimal(outcome.get("price_decimal"))
        if decimal_price:
            fields["price_prob"] = round(1 / decimal_price, 4)
    return fields


def _side_and_line(market: dict[str, Any], outcome: dict[str, Any]) -> tuple[str, Decimal | None]:
    """Over or under and the line. A yes/no touchdown is the same bet as 0.5."""
    side = str(outcome.get("name") or "").strip().lower()
    line = _decimal(outcome.get("point"))
    if market.get("key") == "player_anytime_td" and line is None:
        # Some books answer yes or no, others list the scorer's name for yes.
        return ("under" if side == "no" else "over"), Decimal("0.5")
    return side, line


def _prop_quotes(
    league: str,
    book: str,
    event: dict[str, Any],
    market: dict[str, Any],
    *,
    names: tuple[str, str, str],
    next_game: dict[str, str],
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    # The prop boards show main lines only. Alternates are most of the response,
    # and each stored quote costs one statement per run.
    if market.get("line_type") != "main":
        return []
    prizepicks_name, underdog_name, book_name = names
    market_raw = {"prizepicks": prizepicks_name, "underdog": underdog_name}.get(
        book, book_name
    )
    quotes: list[NormalizedQuote] = []
    for outcome in market.get("outcomes") or []:
        player = _TEAM_SUFFIX.sub("", _text(outcome.get("description")) or "")
        side, line = _side_and_line(market, outcome)
        if not player or line is None or side not in {"over", "under"}:
            continue
        player_key = str(outcome.get("player_id") or player.casefold())
        if next_game.setdefault(player_key, str(event.get("id"))) != str(event.get("id")):
            continue
        variant = None
        is_main: bool | None = True
        if book == "prizepicks":
            # One projection is one quote. PropLine repeats it as over and under.
            side = "pick"
            variant = _text(outcome.get("dfs_odds_type")) or "standard"
            is_main = None
        elif book == "underdog":
            is_main = None
        quotes.append(
            NormalizedQuote(
                league=league,
                kind="prop",
                book=book,
                market_raw=market_raw,
                side=side,
                scraped_at=scraped_at,
                subject_name=player,
                line=line,
                variant=variant,
                is_main=is_main,
                line_updated_at=_datetime(outcome.get("last_change_at")),
                **_event_fields(event),
                **_price_fields(book, outcome),
            )
        )
    return quotes


def _game_quotes(
    league: str,
    book: str,
    event: dict[str, Any],
    market: dict[str, Any],
    *,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    # The pages show main team lines only. Alternates are most of the response.
    if market.get("line_type") != "main":
        return []
    market_raw = _GAME_MARKETS[market["key"]]
    team_total = _text(market.get("team"))
    if market_raw == "total" and team_total:
        market_raw = "team_total"
    fields = _event_fields(event)
    quotes: list[NormalizedQuote] = []
    for outcome in market.get("outcomes") or []:
        line = _decimal(outcome.get("point"))
        if market_raw in {"total", "team_total"}:
            side = str(outcome.get("name") or "").strip().lower()
            team = team_total
            if side not in {"over", "under"}:
                continue
        else:
            side = str(outcome.get("side") or "").strip().lower()
            if side not in {"home", "away"}:
                continue
            team = fields[f"{side}_team"]
        if market_raw != "moneyline" and line is None:
            continue
        quotes.append(
            NormalizedQuote(
                league=league,
                kind="game",
                book=book,
                market_raw=market_raw,
                side=side,
                scraped_at=scraped_at,
                subject_name=team,
                team=team,
                line=line,
                is_main=True,
                line_updated_at=_datetime(outcome.get("last_change_at")),
                **fields,
                **_price_fields(book, outcome),
            )
        )
    return quotes


def run(league: str, *, dry_run: bool = False) -> int:
    """Fetch and publish one league. Returns a process exit code."""
    from src.odds.ingest import ingest_enabled, publish

    api_key = os.environ.get("PROPLINE_API_KEY", "").strip()
    if not api_key:
        logger.error("PROPLINE_API_KEY is not set")
        return 1
    if not dry_run and not ingest_enabled():
        logger.error("ODDS_INGEST_ENABLED is off, so nothing would be saved")
        return 1

    started = time.perf_counter()
    try:
        events = fetch(league, api_key)
    except (requests.RequestException, ValueError) as exc:
        logger.error("propline fetch failed league=%s: %s", league, exc)
        return 1
    fetched = time.perf_counter()
    now = datetime.now(timezone.utc)
    if not upcoming_events(events, now):
        logger.info(
            "propline %s: 0 books, 0 quotes; fetch %.2fs, convert 0.00s, save 0.00s",
            league,
            fetched - started,
        )
        if dry_run:
            return 0
        from src.odds.ingest import clear_league

        if not clear_league(league, scraped_at=now):
            logger.error("propline clear failed league=%s", league)
            return 1
        return 0
    boards = to_boards(league, events, now=now)
    converted = time.perf_counter()

    failed: list[str] = []
    for book, board in sorted(boards.items()):
        counts = {
            kind: sum(quote.kind == kind for quote in board.quotes)
            for kind in ("prop", "game")
        }
        logger.info("propline %s %s: %s", league, book, counts)
        if dry_run:
            continue
        kinds = ("prop",) if book in _NO_TEAM_LINES else ("prop", "game")
        if publish(league, book, board.quotes, scraped_at=board.scraped_at, kinds=kinds) is None:
            failed.append(book)
    logger.info(
        "propline %s: %s books, %s quotes; fetch %.2fs, convert %.2fs, save %.2fs",
        league,
        len(boards),
        sum(len(board.quotes) for board in boards.values()),
        fetched - started,
        converted - fetched,
        time.perf_counter() - converted,
    )
    if failed:
        logger.error("propline publish failed for %s", ", ".join(failed))
    # An offseason league can list no upcoming games. That is a successful empty
    # pull, not a scrape failure.
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="python -m src.odds.propline")
    parser.add_argument("--league", choices=sorted(LEAGUES), default="nba")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and convert, save nothing.")
    args = parser.parse_args(argv)
    return run(args.league, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
