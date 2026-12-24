"""Matchup odds from scraper snapshot files.

NBA (and the other leagues' on-disk boards) are written as Parquet under
``data/props/{book}/{league}/team``. Those files are the odds source. This
reader does not call Sharp, Parlay, or any other keyed odds API.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from app.core.config import DATA_DIR
from app.core.odds_api import get_quotes
from app.core.wnba_abbrevs import abbrev_from_team_name as wnba_abbrev
from app.domains.mlb.team_names import abbrev_from_team_name as mlb_abbrev
from app.schemas.odds import (
    WnbaOddsBoard,
    WnbaOddsBoardLine,
    WnbaOddsBoardSide,
    WnbaOddsBoardTotal,
    WnbaOddsGame,
)

logger = logging.getLogger(__name__)

LA = ZoneInfo("America/Los_Angeles")
_TRICODE = re.compile(r"^[A-Z]{2,3}$")

# sportsbook id, on-disk folder
SCRAPER_BOOKS: tuple[tuple[str, str], ...] = (
    ("pinnacle", "pinnacle"),
    ("prophetx", "prophetx"),
    ("novig", "novig"),
    ("fanduel", "fanduel"),
    ("draftkings", "draftkings"),
    ("bovada", "bovada"),
    ("kalshi", "kalshi"),
    ("polymarket", "polymarket"),
    ("prizepicks", "prizepicks"),
)

# Kalshi and Polymarket list the away team first in "Away vs Home" titles
# and competitor seq 0. Other books treat seq 0 as home.
_AWAY_FIRST_BOOKS = frozenset({"kalshi", "polymarket"})

_NBA_NAMES = {
    "atlanta hawks": "ATL",
    "hawks": "ATL",
    "atlanta": "ATL",
    "boston celtics": "BOS",
    "celtics": "BOS",
    "boston": "BOS",
    "brooklyn nets": "BKN",
    "nets": "BKN",
    "brooklyn": "BKN",
    "charlotte hornets": "CHA",
    "hornets": "CHA",
    "charlotte": "CHA",
    "chicago bulls": "CHI",
    "bulls": "CHI",
    "chicago": "CHI",
    "cleveland cavaliers": "CLE",
    "cavaliers": "CLE",
    "cleveland": "CLE",
    "dallas mavericks": "DAL",
    "mavericks": "DAL",
    "dallas": "DAL",
    "denver nuggets": "DEN",
    "nuggets": "DEN",
    "denver": "DEN",
    "detroit pistons": "DET",
    "pistons": "DET",
    "detroit": "DET",
    "golden state warriors": "GSW",
    "warriors": "GSW",
    "golden state": "GSW",
    "houston rockets": "HOU",
    "rockets": "HOU",
    "houston": "HOU",
    "indiana pacers": "IND",
    "pacers": "IND",
    "indiana": "IND",
    "la clippers": "LAC",
    "los angeles clippers": "LAC",
    "los angeles c": "LAC",
    "clippers": "LAC",
    "la lakers": "LAL",
    "los angeles lakers": "LAL",
    "los angeles l": "LAL",
    "lakers": "LAL",
    "memphis grizzlies": "MEM",
    "grizzlies": "MEM",
    "memphis": "MEM",
    "miami heat": "MIA",
    "heat": "MIA",
    "miami": "MIA",
    "milwaukee bucks": "MIL",
    "bucks": "MIL",
    "milwaukee": "MIL",
    "minnesota timberwolves": "MIN",
    "timberwolves": "MIN",
    "minnesota": "MIN",
    "new orleans pelicans": "NOP",
    "pelicans": "NOP",
    "new orleans": "NOP",
    "new york knicks": "NYK",
    "knicks": "NYK",
    "new york": "NYK",
    "oklahoma city thunder": "OKC",
    "thunder": "OKC",
    "oklahoma city": "OKC",
    "orlando magic": "ORL",
    "magic": "ORL",
    "orlando": "ORL",
    "philadelphia 76ers": "PHI",
    "76ers": "PHI",
    "sixers": "PHI",
    "philadelphia": "PHI",
    "phoenix suns": "PHX",
    "suns": "PHX",
    "phoenix": "PHX",
    "portland trail blazers": "POR",
    "trail blazers": "POR",
    "blazers": "POR",
    "portland": "POR",
    "sacramento kings": "SAC",
    "kings": "SAC",
    "sacramento": "SAC",
    "san antonio spurs": "SAS",
    "spurs": "SAS",
    "san antonio": "SAS",
    "toronto raptors": "TOR",
    "raptors": "TOR",
    "toronto": "TOR",
    "utah jazz": "UTA",
    "jazz": "UTA",
    "utah": "UTA",
    "washington wizards": "WAS",
    "wizards": "WAS",
    "washington": "WAS",
}

_TRICODE_ALIASES = {
    "GS": "GSW",
    "NO": "NOP",
    "NY": "NYK",
    "PHO": "PHX",
    "SA": "SAS",
    "WSH": "WAS",
    "BK": "BKN",
}

# ESPN NFL tricodes, plus book aliases that should collapse onto them.
_NFL_ABBREV_ALIASES = {
    "ARI": "ARI",
    "ATL": "ATL",
    "BAL": "BAL",
    "BUF": "BUF",
    "CAR": "CAR",
    "CHI": "CHI",
    "CIN": "CIN",
    "CLE": "CLE",
    "DAL": "DAL",
    "DEN": "DEN",
    "DET": "DET",
    "GB": "GB",
    "HOU": "HOU",
    "IND": "IND",
    "JAC": "JAX",
    "JAX": "JAX",
    "KC": "KC",
    "LA": "LAR",
    "LAC": "LAC",
    "LAR": "LAR",
    "LV": "LV",
    "MIA": "MIA",
    "MIN": "MIN",
    "NE": "NE",
    "NO": "NO",
    "NYG": "NYG",
    "NYJ": "NYJ",
    "PHI": "PHI",
    "PIT": "PIT",
    "SEA": "SEA",
    "SF": "SF",
    "TB": "TB",
    "TEN": "TEN",
    "WAS": "WSH",
    "WSH": "WSH",
}

_NFL_NAMES = {
    "arizona cardinals": "ARI",
    "cardinals": "ARI",
    "arizona": "ARI",
    "atlanta falcons": "ATL",
    "falcons": "ATL",
    "atlanta": "ATL",
    "baltimore ravens": "BAL",
    "ravens": "BAL",
    "baltimore": "BAL",
    "buffalo bills": "BUF",
    "bills": "BUF",
    "buffalo": "BUF",
    "carolina panthers": "CAR",
    "panthers": "CAR",
    "carolina": "CAR",
    "chicago bears": "CHI",
    "bears": "CHI",
    "chicago": "CHI",
    "cincinnati bengals": "CIN",
    "bengals": "CIN",
    "cincinnati": "CIN",
    "cleveland browns": "CLE",
    "browns": "CLE",
    "cleveland": "CLE",
    "dallas cowboys": "DAL",
    "cowboys": "DAL",
    "dallas": "DAL",
    "denver broncos": "DEN",
    "broncos": "DEN",
    "denver": "DEN",
    "detroit lions": "DET",
    "lions": "DET",
    "detroit": "DET",
    "green bay packers": "GB",
    "packers": "GB",
    "green bay": "GB",
    "houston texans": "HOU",
    "texans": "HOU",
    "houston": "HOU",
    "indianapolis colts": "IND",
    "colts": "IND",
    "indianapolis": "IND",
    "jacksonville jaguars": "JAX",
    "jaguars": "JAX",
    "jacksonville": "JAX",
    "kansas city chiefs": "KC",
    "chiefs": "KC",
    "kansas city": "KC",
    "los angeles chargers": "LAC",
    "la chargers": "LAC",
    "los angeles c": "LAC",
    "chargers": "LAC",
    "los angeles rams": "LAR",
    "la rams": "LAR",
    "los angeles r": "LAR",
    "rams": "LAR",
    "las vegas raiders": "LV",
    "raiders": "LV",
    "las vegas": "LV",
    "miami dolphins": "MIA",
    "dolphins": "MIA",
    "miami": "MIA",
    "minnesota vikings": "MIN",
    "vikings": "MIN",
    "minnesota": "MIN",
    "new england patriots": "NE",
    "patriots": "NE",
    "new england": "NE",
    "new orleans saints": "NO",
    "saints": "NO",
    "new orleans": "NO",
    "new york giants": "NYG",
    "ny giants": "NYG",
    "new york g": "NYG",
    "giants": "NYG",
    "new york jets": "NYJ",
    "ny jets": "NYJ",
    "new york j": "NYJ",
    "jets": "NYJ",
    "philadelphia eagles": "PHI",
    "eagles": "PHI",
    "philadelphia": "PHI",
    "pittsburgh steelers": "PIT",
    "steelers": "PIT",
    "pittsburgh": "PIT",
    "seattle seahawks": "SEA",
    "seahawks": "SEA",
    "seattle": "SEA",
    "san francisco 49ers": "SF",
    "49ers": "SF",
    "niners": "SF",
    "san francisco": "SF",
    "tampa bay buccaneers": "TB",
    "buccaneers": "TB",
    "bucs": "TB",
    "tampa bay": "TB",
    "tennessee titans": "TEN",
    "titans": "TEN",
    "tennessee": "TEN",
    "washington commanders": "WSH",
    "commanders": "WSH",
    "washington": "WSH",
}

_KALSHI_NFL_EVENT_ID = re.compile(r"^\d{2}[A-Z]{3}\d{2}([A-Z]{4,6})$")


def nba_abbrev(label: str | None) -> str | None:
    text = str(label or "").strip()
    if not text:
        return None
    mapped = _NBA_NAMES.get(text.lower())
    if mapped:
        return mapped
    parts = text.split()
    head = parts[0].upper() if parts else ""
    if _TRICODE.match(head):
        if head == "LA":
            rest = " ".join(parts[1:]).lower()
            return "LAC" if "clip" in rest else "LAL"
        return _TRICODE_ALIASES.get(head, head)
    return None


def nfl_abbrev(label: str | None) -> str | None:
    text = str(label or "").strip()
    if not text:
        return None
    mapped = _NFL_NAMES.get(text.lower())
    if mapped:
        return mapped
    upper = text.upper()
    if upper in _NFL_ABBREV_ALIASES:
        return _NFL_ABBREV_ALIASES[upper]
    parts = text.split()
    head = parts[0].upper() if parts else ""
    rest = " ".join(parts[1:]).lower()
    if head == "LA":
        if "charge" in rest:
            return "LAC"
        if "ram" in rest or not rest:
            return "LAR"
        return None
    if head in _NFL_ABBREV_ALIASES:
        return _NFL_ABBREV_ALIASES[head]
    return None


def _abbrev_for_league(league: str, label: str | None) -> str | None:
    name = league.strip().lower()
    if name == "nfl":
        return nfl_abbrev(label)
    if name == "mlb":
        return mlb_abbrev(label)
    if name == "wnba":
        return wnba_abbrev(label)
    return nba_abbrev(label)


def games_from_payload(
    sportsbook: str,
    payload: dict[str, Any],
    *,
    league: str = "nba",
) -> list[WnbaOddsGame]:
    """Turn one team snapshot document into per-game boards."""
    if not isinstance(payload, dict):
        return []
    quotes_by_game: dict[tuple[str, str], dict[str, Any]] = {}
    for event_name, start, market, row in _iter_quotes(payload):
        sides = _event_sides(
            event_name,
            payload_game=row.get("_game"),
            sportsbook=sportsbook,
            league=league,
        )
        if sides is None:
            continue
        away_name, home_name = sides
        away = _abbrev_for_league(league, away_name)
        home = _abbrev_for_league(league, home_name)
        if not away or not home or away == home:
            continue
        bucket = quotes_by_game.setdefault(
            (away, home),
            {
                "start": start,
                "money": {},
                "spread": {},
                "total": {},
                "spread_quotes": [],
                "total_quotes": [],
            },
        )
        if start and not bucket["start"]:
            bucket["start"] = start
        _store_quote(bucket, market, row, away, home, league=league)

    games: list[WnbaOddsGame] = []
    for (away, home), bucket in quotes_by_game.items():
        _select_main_lines(bucket, away, home)
        game = _game_from_bucket(sportsbook, away, home, bucket)
        if game is not None:
            games.append(game)
    games.sort(key=lambda game: (game.game_date or "", game.home_abbrev, game.away_abbrev))
    return games


def load_scraper_team_odds(
    league: str,
    *,
    root: Path | None = None,
) -> list[WnbaOddsGame]:
    """Latest full-game board from each scraper that has a team snapshot."""
    base = Path(root) if root is not None else DATA_DIR
    league_name = league.strip().lower()
    games: list[WnbaOddsGame] = []
    for sportsbook, folder in SCRAPER_BOOKS:
        try:
            payload = _latest_payload(base / folder / league_name / "team")
        except Exception:
            logger.warning(
                "scraper team snapshot unreadable book=%s league=%s",
                sportsbook,
                league_name,
                exc_info=True,
            )
            continue
        if payload is None:
            continue
        try:
            games.extend(games_from_payload(sportsbook, payload, league=league_name))
        except Exception:
            logger.warning(
                "scraper team odds skipped book=%s league=%s",
                sportsbook,
                league_name,
                exc_info=True,
            )
    return games


def load_api_team_odds(league: str) -> list[WnbaOddsGame]:
    """Full-game boards from the odds API, for leagues with no snapshot files.

    Same games and book order as ``load_scraper_team_odds``.
    """
    league_name = league.strip().lower()
    by_book: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
    # Soonest first, so a rematch later in the week does not replace the next game.
    quotes = sorted(
        (quote for quote in get_quotes(league_name, "game") if quote.get("is_main")),
        key=lambda quote: str(quote.get("start_time") or ""),
    )
    for quote in quotes:
        market = quote.get("market_raw")
        if market not in {"moneyline", "spread", "total"}:
            continue
        away = _abbrev_for_league(league_name, quote.get("away_team"))
        home = _abbrev_for_league(league_name, quote.get("home_team"))
        if not away or not home or away == home:
            continue
        start = quote.get("start_time")
        bucket = by_book.setdefault(str(quote.get("book")), {}).setdefault(
            (away, home),
            {
                "start": start,
                "money": {},
                "spread": {},
                "total": {},
                "spread_quotes": [],
                "total_quotes": [],
            },
        )
        if start != bucket["start"]:
            continue
        row = {
            "american": quote.get("price_american"),
            "line": quote.get("line"),
            "side": quote.get("side"),
            "team": quote.get("team"),
        }
        _store_quote(bucket, market, row, away, home, league=league_name)

    games: list[WnbaOddsGame] = []
    preferred = [book for book, _folder in SCRAPER_BOOKS if book != "prizepicks"]
    preferred += ["hardrock", "fanatics", "betmgm", "betrivers", "thescore", "fliff"]
    extra = sorted(book for book in by_book if book not in preferred and book != "prizepicks")
    for sportsbook in (*preferred, *extra):
        # PropLine has no PrizePicks team lines, so any here are left over from
        # the last scraper run and nothing will update them.
        for (away, home), bucket in by_book.get(sportsbook, {}).items():
            _select_main_lines(bucket, away, home)
            game = _game_from_bucket(sportsbook, away, home, bucket)
            if game is not None:
                games.append(game)
    return games


def _latest_payload(folder: Path) -> dict[str, Any] | None:
    if not folder.is_dir():
        return None
    files = sorted(path for path in folder.glob("*.parquet") if path.is_file())
    if not files:
        return None
    frame = pd.read_parquet(files[-1])
    if frame.empty or "payload" not in frame.columns:
        return None
    payload = json.loads(frame["payload"].iloc[0])
    return payload if isinstance(payload, dict) else None


def _iter_quotes(payload: dict[str, Any]):
    lines = payload.get("game_lines")
    if isinstance(lines, list):
        for row in lines:
            if not isinstance(row, dict):
                continue
            market = str(row.get("market") or "").lower()
            if market not in {"moneyline", "spread", "total"}:
                continue
            yield row.get("event_name"), row.get("start_time"), market, row
        return

    games = payload.get("games")
    if not isinstance(games, list):
        return
    for game in games:
        if not isinstance(game, dict):
            continue
        event_name = game.get("label") or game.get("name")
        start = game.get("start_time") or game.get("scheduled")
        markets = game.get("team_markets")
        if not isinstance(markets, dict):
            continue
        for market, blocks in markets.items():
            market_name = str(market or "").lower()
            if market_name not in {"moneyline", "spread", "total"}:
                continue
            if not isinstance(blocks, list):
                continue
            for row in _flatten_market(blocks):
                tagged = dict(row)
                tagged["_game"] = game
                yield event_name, start, market_name, tagged


def _flatten_market(blocks: list[Any]) -> list[dict[str, Any]]:
    if not blocks or not isinstance(blocks[0], dict):
        return []
    if "lines" not in blocks[0]:
        return [row for row in blocks if isinstance(row, dict)]
    flat: list[dict[str, Any]] = []
    for block in blocks:
        if not isinstance(block, dict) or block.get("is_alternate"):
            continue
        if not _full_game_period(block.get("period")):
            continue
        for line in block.get("lines") or []:
            if isinstance(line, dict):
                flat.append(line)
    return flat


def _full_game_period(period: Any) -> bool:
    if period is None or period == 0 or period == "0":
        return True
    if isinstance(period, dict):
        if period.get("main") is False:
            return False
        description = str(period.get("description") or "Game").lower()
        return description in {"game", "full game", "fg"}
    return False


def _event_sides(
    event_name: Any,
    *,
    payload_game: dict[str, Any] | None,
    sportsbook: str,
    league: str = "nba",
) -> tuple[str, str] | None:
    if isinstance(payload_game, dict):
        from_lines = _sides_from_game(
            payload_game, sportsbook=sportsbook, league=league
        )
        if from_lines is not None:
            return from_lines
    text = str(event_name or "")
    for separator in (" @ ", " at "):
        if separator in text:
            away, home = text.split(separator, 1)
            away, home = away.strip(), home.strip()
            if away and home:
                return away, home
    for separator in (" vs. ", " vs "):
        if separator in text:
            left, right = text.split(separator, 1)
            left, right = left.strip(), right.strip()
            if left and right:
                if sportsbook in _AWAY_FIRST_BOOKS:
                    return left, right
                # Other books that use "vs" list home first.
                return right, left
    return None


def _kalshi_nfl_sides_from_event_id(event_id: Any) -> tuple[str, str] | None:
    match = _KALSHI_NFL_EVENT_ID.fullmatch(str(event_id or "").strip().upper())
    if match is None:
        return None
    rest = match.group(1)
    splits: list[tuple[str, str]] = []
    for index in range(2, len(rest) - 1):
        away = _NFL_ABBREV_ALIASES.get(rest[:index])
        home = _NFL_ABBREV_ALIASES.get(rest[index:])
        if away and home and away != home:
            splits.append((away, home))
    if len(splits) == 1:
        return splits[0]
    return None


def _sides_from_game(
    game: dict[str, Any], *, sportsbook: str, league: str = "nba"
) -> tuple[str, str] | None:
    if league.strip().lower() == "nfl" and sportsbook == "kalshi":
        # NFL Kalshi titles are not consistently away-then-home; the event id is.
        from_event_id = _kalshi_nfl_sides_from_event_id(game.get("event_id"))
        if from_event_id is not None:
            return from_event_id
    competitors = game.get("competitors")
    if isinstance(competitors, list) and len(competitors) >= 2:
        ordered = sorted(
            (row for row in competitors if isinstance(row, dict)),
            key=lambda row: int(row.get("seq") or 0),
        )
        if len(ordered) >= 2:
            first = _competitor_label(ordered[0])
            second = _competitor_label(ordered[1])
            if first and second:
                if sportsbook in _AWAY_FIRST_BOOKS:
                    return first, second
                return second, first

    markets = game.get("team_markets")
    if not isinstance(markets, dict):
        return None
    home = away = None
    for row in _flatten_market(markets.get("moneyline") or []):
        side = str(row.get("side") or "").lower()
        team = row.get("team") or row.get("name")
        if side == "home" and team:
            home = str(team)
        elif side == "away" and team:
            away = str(team)
    if away and home:
        return away, home
    return None


def _competitor_label(row: dict[str, Any]) -> str | None:
    abbrev = row.get("abbreviation")
    if abbrev:
        return str(abbrev)
    name = row.get("name")
    return str(name) if name else None


def _store_quote(
    bucket: dict[str, Any],
    market: str,
    row: dict[str, Any],
    away: str,
    home: str,
    *,
    league: str = "nba",
) -> None:
    price = _price(row.get("american") if "american" in row else row.get("american_price"))
    line = _line(row.get("line") if "line" in row else row.get("points"))
    side = str(row.get("side") or "").lower()
    team_label = row.get("team") or row.get("name") or row.get("side")
    team = _team_abbrev(team_label, league=league)
    if market == "total" or side in {"over", "under"}:
        total_side = side if side in {"over", "under"} else _total_side(team_label)
        if total_side and line is not None:
            bucket["total_quotes"].append((total_side, line, price))
            bucket["total"].setdefault(total_side, (line, price))
        return
    if team is None and side == "home":
        team = home
    elif team is None and side == "away":
        team = away
    if team not in {away, home}:
        return
    if market == "moneyline":
        bucket["money"].setdefault(team, price)
    elif market == "spread" and line is not None:
        bucket["spread_quotes"].append((team, line, price))
        bucket["spread"].setdefault(team, (line, price))


def _price_balance(price_a: int | None, price_b: int | None) -> float:
    def distance(price: int | None) -> float:
        if price is None:
            return 10_000.0
        return float(abs(price - (-110)))

    return distance(price_a) + distance(price_b)


def _select_main_lines(bucket: dict[str, Any], away: str, home: str) -> None:
    # Polymarket snapshots list alternate spreads and totals first, without an
    # is_alternate flag, so the main line is the pair closest to -110/-110.
    spread_quotes: list[tuple[str, float, int | None]] = bucket.get("spread_quotes") or []
    by_team_line = {(team, line): price for team, line, price in spread_quotes}
    best_spread: dict[str, tuple[float, int | None]] | None = None
    best_spread_score: float | None = None
    for team, line, price in spread_quotes:
        if team != away:
            continue
        home_line = -line
        if (home, home_line) not in by_team_line:
            continue
        score = _price_balance(price, by_team_line[(home, home_line)])
        if best_spread_score is None or score < best_spread_score:
            best_spread_score = score
            best_spread = {
                away: (line, price),
                home: (home_line, by_team_line[(home, home_line)]),
            }
    if best_spread is not None:
        bucket["spread"] = best_spread

    total_quotes: list[tuple[str, float, int | None]] = bucket.get("total_quotes") or []
    overs = {line: price for side, line, price in total_quotes if side == "over"}
    unders = {line: price for side, line, price in total_quotes if side == "under"}
    best_total_line: float | None = None
    best_total_score: float | None = None
    for line, over_price in overs.items():
        if line not in unders:
            continue
        score = _price_balance(over_price, unders[line])
        if best_total_score is None or score < best_total_score:
            best_total_score = score
            best_total_line = line
    if best_total_line is not None:
        bucket["total"] = {
            "over": (best_total_line, overs[best_total_line]),
            "under": (best_total_line, unders[best_total_line]),
        }


def _game_from_bucket(
    sportsbook: str,
    away: str,
    home: str,
    bucket: dict[str, Any],
) -> WnbaOddsGame | None:
    money: dict[str, int | None] = bucket["money"]
    spread: dict[str, tuple[float, int | None]] = bucket["spread"]
    total: dict[str, tuple[float, int | None]] = bucket["total"]
    if not money and not spread and not total:
        return None

    away_spread = spread.get(away)
    home_spread = spread.get(home)
    favorite_team = None
    favorite_line = None
    for team, (line, _price) in spread.items():
        if line < 0 and (favorite_line is None or line < favorite_line):
            favorite_team = team
            favorite_line = line
    if favorite_team is None and spread:
        favorite_team, (favorite_line, _price) = next(iter(spread.items()))

    over = total.get("over")
    under = total.get("under")
    total_line = over[0] if over else under[0] if under else None

    board = WnbaOddsBoard(
        away=WnbaOddsBoardSide(
            moneyline=money.get(away),
            spread=(
                WnbaOddsBoardLine(line=away_spread[0], price=away_spread[1])
                if away_spread
                else None
            ),
            total=(
                WnbaOddsBoardTotal(side="over", line=over[0], price=over[1])
                if over
                else None
            ),
        ),
        home=WnbaOddsBoardSide(
            moneyline=money.get(home),
            spread=(
                WnbaOddsBoardLine(line=home_spread[0], price=home_spread[1])
                if home_spread
                else None
            ),
            total=(
                WnbaOddsBoardTotal(side="under", line=under[0], price=under[1])
                if under
                else None
            ),
        ),
    )
    return WnbaOddsGame(
        home_abbrev=home,
        away_abbrev=away,
        spread_team_abbrev=favorite_team,
        spread_line=favorite_line,
        total=total_line,
        away_moneyline=money.get(away),
        home_moneyline=money.get(home),
        game_date=_game_date(bucket.get("start")),
        sportsbook=sportsbook,
        board=board,
    )


def _team_abbrev(label: Any, *, league: str = "nba") -> str | None:
    text = str(label or "").strip()
    direct = _abbrev_for_league(league, text)
    if direct:
        return direct
    # "PHI -8.5" / "Dallas Mavericks +8.5"
    head = re.split(r"\s+[+-]?\d", text, maxsplit=1)[0].strip()
    if head and head != text:
        return _abbrev_for_league(league, head)
    return None


def _total_side(label: Any) -> str | None:
    text = str(label or "").strip().lower()
    if text.startswith("over"):
        return "over"
    if text.startswith("under"):
        return "under"
    return None


def _price(raw: Any) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        try:
            return int(float(raw))
        except (TypeError, ValueError):
            return None


def _line(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _game_date(raw: Any) -> str | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, datetime):
        stamp = raw if raw.tzinfo else raw.replace(tzinfo=ZoneInfo("UTC"))
        return stamp.astimezone(LA).date().isoformat()
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ZoneInfo("UTC"))
    return stamp.astimezone(LA).date().isoformat()
