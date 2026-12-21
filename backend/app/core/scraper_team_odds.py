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


def games_from_payload(sportsbook: str, payload: dict[str, Any]) -> list[WnbaOddsGame]:
    """Turn one team snapshot document into per-game boards."""
    if not isinstance(payload, dict):
        return []
    quotes_by_game: dict[tuple[str, str], dict[str, Any]] = {}
    for event_name, start, market, row in _iter_quotes(payload):
        sides = _event_sides(
            event_name, payload_game=row.get("_game"), sportsbook=sportsbook
        )
        if sides is None:
            continue
        away_name, home_name = sides
        away = nba_abbrev(away_name)
        home = nba_abbrev(home_name)
        if not away or not home or away == home:
            continue
        bucket = quotes_by_game.setdefault(
            (away, home),
            {
                "start": start,
                "money": {},
                "spread": {},
                "total": {},
            },
        )
        if start and not bucket["start"]:
            bucket["start"] = start
        _store_quote(bucket, market, row, away, home)

    games: list[WnbaOddsGame] = []
    for (away, home), bucket in quotes_by_game.items():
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
            games.extend(games_from_payload(sportsbook, payload))
        except Exception:
            logger.warning(
                "scraper team odds skipped book=%s league=%s",
                sportsbook,
                league_name,
                exc_info=True,
            )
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
) -> tuple[str, str] | None:
    if isinstance(payload_game, dict):
        from_lines = _sides_from_game(payload_game, sportsbook=sportsbook)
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


def _sides_from_game(
    game: dict[str, Any], *, sportsbook: str
) -> tuple[str, str] | None:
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
) -> None:
    price = _price(row.get("american") if "american" in row else row.get("american_price"))
    line = _line(row.get("line") if "line" in row else row.get("points"))
    side = str(row.get("side") or "").lower()
    team_label = row.get("team") or row.get("name") or row.get("side")
    team = _team_abbrev(team_label)
    if market == "total" or side in {"over", "under"}:
        total_side = side if side in {"over", "under"} else _total_side(team_label)
        if total_side and line is not None:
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
        bucket["spread"].setdefault(team, (line, price))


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


def _team_abbrev(label: Any) -> str | None:
    text = str(label or "").strip()
    direct = nba_abbrev(text)
    if direct:
        return direct
    # "PHI -8.5" / "Dallas Mavericks +8.5"
    head = re.split(r"\s+[+-]?\d", text, maxsplit=1)[0].strip()
    if head and head != text:
        return nba_abbrev(head)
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
