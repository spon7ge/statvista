"""Full-game team lines from the PrizePicks sport page.

Player props stay on ``/projections``. Winners, spreads, and totals are rendered
on ``https://www.prizepicks.com/sport/{league}`` as payout multipliers (``2x``
is even money, stake included). Period boards are not on that card.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

import requests

from src.scrapers.underdog_team_lines import TeamLine

logger = logging.getLogger(__name__)

_SPORT_SLUGS = {
    "NBA": "nba",
    "NFL": "nfl",
    "MLB": "mlb",
    "WNBA": "wnba",
    "TENNIS": "tennis",
}
_PAGE_URL = "https://www.prizepicks.com/sport/{slug}"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html",
}
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_DATE = re.compile(
    r"^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), "
    r"[A-Z][a-z]+ \d{1,2}, \d{4}$"
)
_CELL = re.compile(r"^([A-Z]{2,4}) (Win|Spread|Total)\b")
_MARKETS = {"Win": "moneyline", "Spread": "spread", "Total": "total"}
_ABBR = re.compile(r"[A-Z]{2,4}")
_WHITESPACE = re.compile(r"\s+")


def multiplier_to_american(multiplier: float) -> int | None:
    """Convert a PrizePicks ``Nx`` payout into American odds.

    ``2x`` returns the stake plus an equal profit, which is +100.
    """
    if multiplier <= 1:
        return None
    if multiplier >= 2:
        return int(round((multiplier - 1) * 100))
    return int(round(-100 / (multiplier - 1)))


def extract_team_lines(html: str, sport_id: str) -> list[TeamLine]:
    """Full-game moneyline, spread, and total from one sport page."""
    parser = _SportPageParser()
    parser.feed(html)
    parser.close()
    sport = sport_id.strip().upper()
    seen: set[str] = set()
    rows: list[TeamLine] = []
    for game in parser.games:
        built = _rows_for_game(game, sport)
        if not built:
            continue
        event_name = built[0].event_name
        if event_name in seen:
            continue
        seen.add(event_name)
        rows.extend(built)
    return rows


def fetch_team_lines(league: str) -> list[TeamLine]:
    """Download one league's sport page and return its full-game team lines."""
    key = league.strip().upper()
    slug = _SPORT_SLUGS.get(key)
    if slug is None:
        raise ValueError(f"No PrizePicks sport page for league {league!r}")
    url = _PAGE_URL.format(slug=slug)
    try:
        response = requests.get(url, headers=_HEADERS, timeout=30)
    except requests.RequestException as exc:
        logger.error("PrizePicks sport page request failed for %s: %s", key, exc)
        raise
    if response.status_code == 404:
        logger.info("PrizePicks has no sport page for %s", key)
        return []
    if response.status_code != 200:
        logger.error(
            "PrizePicks sport page for %s returned HTTP %s",
            key,
            response.status_code,
        )
        raise RuntimeError(
            f"PrizePicks sport page for {key} returned HTTP {response.status_code}"
        )
    lines = extract_team_lines(response.text or "", key)
    logger.info("PrizePicks %s team lines: %s", key, len(lines))
    return lines


def lines_for_league(
    team_lines: list[TeamLine] | None,
    league: str,
) -> list[TeamLine] | None:
    """Keep lines for ``league``. ``None`` means the caller did not fetch any."""
    if team_lines is None:
        return None
    wanted = league.strip().upper()
    return [line for line in team_lines if line.sport_id.upper() == wanted]


def write_projections_and_team(
    path: str,
    export: dict[str, Any],
    team_lines: list[TeamLine],
) -> tuple[str, str]:
    """Write the prop snapshot and a sibling team-line snapshot."""
    from src.scrapers.snapshot_io import write_props_and_team

    props = dict(export)
    props["game_lines"] = []
    team = {
        "source": export.get("source"),
        "league": export.get("league"),
        "fetched_at": export.get("fetched_at"),
        "raw_snapshot": export.get("raw_snapshot"),
        "count": 0,
        "projections": [],
        "game_lines": [line.to_dict() for line in team_lines],
    }
    props_path, team_path = write_props_and_team(path, props, team)
    from src.odds.ingest import publish_team_lines

    publish_team_lines(
        str(export.get("league") or ""),
        "prizepicks",
        team["game_lines"],
        fetched_at=export.get("fetched_at"),
    )
    return str(props_path), str(team_path)


@dataclass
class _Game:
    heading: str
    start_time: str | None
    teams: list[tuple[str, str]] = field(default_factory=list)
    cells: list[dict[str, Any]] = field(default_factory=list)


class _SportPageParser(HTMLParser):
    """Pull matchup headings and Game Projections cells out of the sport page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.games: list[_Game] = []
        self._date: str | None = None
        self._current: _Game | None = None
        self._mode: str | None = None
        self._heading_depth = 0
        self._heading_text: list[str] = []
        self._anchor: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _HEADINGS:
            self._heading_depth += 1
            if self._heading_depth == 1:
                self._heading_text = []
            return
        if self._heading_depth:
            return
        attr = {key: value or "" for key, value in attrs}
        if tag == "a":
            self._anchor = {"label": attr.get("aria-label", ""), "text": [], "imgs": []}
            return
        if tag == "img" and self._anchor is not None:
            self._anchor["imgs"].append((attr.get("src", ""), attr.get("alt", "")))

    def handle_endtag(self, tag: str) -> None:
        if tag in _HEADINGS and self._heading_depth:
            self._heading_depth -= 1
            if self._heading_depth == 0:
                self._on_heading(_clean(" ".join(self._heading_text)))
            return
        if self._heading_depth:
            return
        if tag == "a" and self._anchor is not None:
            self._finish_anchor(self._anchor)
            self._anchor = None

    def handle_data(self, data: str) -> None:
        if self._heading_depth:
            self._heading_text.append(data)
            return
        if self._anchor is not None:
            self._anchor["text"].append(data)

    def close(self) -> None:
        self._flush()
        super().close()

    def _on_heading(self, text: str) -> None:
        if _DATE.match(text):
            parsed = datetime.strptime(text, "%A, %B %d, %Y").replace(tzinfo=timezone.utc)
            self._date = parsed.strftime("%Y-%m-%dT%H:%M:%SZ")
            return
        if text in {"Game Projections", "Player Projections"}:
            self._mode = "game" if text == "Game Projections" else "player"
            return
        if "@" in text:
            self._flush()
            self._current = _Game(heading=text, start_time=self._date)
            self._mode = None

    def _finish_anchor(self, anchor: dict[str, Any]) -> None:
        if self._current is None or self._mode == "player":
            return
        label = anchor["label"]
        text = _clean(" ".join(anchor["text"]))
        if label.startswith("See ") and label.endswith(" stats"):
            abbrs = _ABBR.findall(text)
            alt = next((alt for _src, alt in anchor["imgs"] if alt), "")
            full = _team_name(alt) or label.removeprefix("See ").removesuffix(" stats")
            abbr = abbrs[-1] if abbrs else ""
            if abbr and all(existing != abbr for existing, _full in self._current.teams):
                self._current.teams.append((abbr, full))
            return
        if self._mode != "game":
            return
        match = _CELL.match(label)
        if match is None:
            return
        self._current.cells.append(
            {
                "abbr": match.group(1),
                "kind": match.group(2),
                "text": text,
                "imgs": [src for src, _alt in anchor["imgs"]],
            }
        )

    def _flush(self) -> None:
        if self._current is not None:
            self.games.append(self._current)
        self._current = None


def _rows_for_game(game: _Game, sport_id: str) -> list[TeamLine]:
    names = {abbr: full for abbr, full in game.teams}
    event_name = _event_name(game)
    buckets: dict[str, dict[str, tuple[float | None, int]]] = {
        "moneyline": {},
        "spread": {},
        "total": {},
    }
    for cell in game.cells:
        market = _MARKETS[cell["kind"]]
        priced = _price_cell(cell)
        if priced is None:
            continue
        side, line, american = priced
        if market != "total":
            side = names.get(cell["abbr"], cell["abbr"])
        bucket = buckets[market]
        if side not in bucket:
            bucket[side] = (line, american)

    rows: list[TeamLine] = []
    for market in ("moneyline", "spread", "total"):
        sides = buckets[market]
        if len(sides) != 2:
            continue
        for side, (line, american) in sides.items():
            rows.append(
                TeamLine(
                    market=market,
                    side=side,
                    line=line,
                    american=american,
                    event_name=event_name,
                    start_time=game.start_time,
                    sport_id=sport_id,
                )
            )
    return rows


def _price_cell(
    cell: dict[str, Any],
) -> tuple[str, float | None, int] | None:
    multiplier = _multiplier(cell["text"])
    if multiplier is None:
        return None
    american = multiplier_to_american(multiplier)
    if american is None:
        return None
    imgs = " ".join(cell["imgs"])
    if cell["kind"] == "Win":
        return cell["abbr"], None, american
    number = _line_number(cell["text"])
    if number is None:
        return None
    if cell["kind"] == "Spread":
        signed = _signed_spread(number, imgs)
        if signed is None:
            return None
        return cell["abbr"], signed, american
    side = _total_side(imgs)
    if side is None:
        return None
    return side, abs(number), american


def _multiplier(text: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)x\b", text)
    if match is None:
        return None
    return float(match.group(1))


def _line_number(text: str) -> float | None:
    without_price = re.sub(r"(\d+(?:\.\d+)?)x\b", " ", text)
    match = re.search(r"\d+(?:\.\d+)?", without_price)
    if match is None:
        return None
    return float(match.group(0))


def _signed_spread(number: float, imgs: str) -> float | None:
    magnitude = abs(number)
    if "spread-minus" in imgs:
        return -magnitude
    if "spread-plus" in imgs:
        return magnitude
    return None


def _total_side(imgs: str) -> str | None:
    if "arrow-up" in imgs:
        return "over"
    if "arrow-down" in imgs:
        return "under"
    return None


def _event_name(game: _Game) -> str:
    if len(game.teams) >= 2:
        return f"{game.teams[0][1]} @ {game.teams[1][1]}"
    parts = [part.strip() for part in game.heading.split("@")]
    if len(parts) == 2 and parts[0] and parts[1]:
        return f"{parts[0]} @ {parts[1]}"
    return game.heading


def _team_name(alt: str) -> str:
    name = alt.strip()
    for suffix in (" helmet", " logo"):
        if name.lower().endswith(suffix):
            return name[: -len(suffix)].strip()
    return name


def _clean(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()
