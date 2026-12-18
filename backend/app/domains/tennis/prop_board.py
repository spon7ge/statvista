"""Assemble GET /api/tennis/props/board from the books the tennis scrapers publish.

L5, L10, and L15 use this season's Tennis My Life matches. H2H uses every
archived meeting with the upcoming opponent. A listed start time still drops
props after the match starts; rows with no start stay on the board.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.core.odds_snapshots import (
    fetch_latest_bovada,
    fetch_latest_draftkings,
    fetch_latest_fanduel,
    fetch_latest_kalshi,
    fetch_latest_novig,
    fetch_latest_pinnacle,
    fetch_latest_prizepicks,
    fetch_latest_prophetx,
    fetch_latest_underdog,
)
from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.pregame_props import prop_still_upcoming
from app.domains.betting.prop_stat_keys import display_stat_label
from app.domains.nba.prop_board_cluster import (
    BOOK_CHIP_ORDER,
    BoardQuote,
    Cluster,
    cluster_quotes,
    consensus_ip_pct,
    round_line,
)
from app.domains.nba.prop_board_mains import (
    MainLineIndex,
    _as_datetime,
    _main_from_snapshot_rows,
    _parse_american,
)
from app.domains.nba.schemas_prop_board import (
    GameValue,
    HitCount,
    NbaPropBoardBookChip,
    NbaPropBoardResponse,
    NbaPropBoardRow,
    Side,
)
from app.domains.tennis.prop_board_form import (
    HitContext,
    h2h_count,
    h2h_rate,
    hit_rates,
    l10_snapshot,
    load_hit_context,
)
from app.domains.tennis.prop_stat_keys import canonical_tennis_stat_key
from app.providers.espn.tennis_headshots import headshots_by_player

logger = logging.getLogger(__name__)

PRIZEPICKS_AMERICAN = -137
_VALID_SIDES: tuple[str, ...] = ("over", "under")


class UnknownBoardBookError(ValueError):
    """Raised when ``book`` is not one of the tennis board's books."""


def resolve_board_book(book: str | None) -> str:
    if book is None:
        return "prizepicks"
    if book not in BOOK_CHIP_ORDER:
        raise UnknownBoardBookError(book)
    return book


def collect_board_quotes() -> tuple[list[BoardQuote], dict[str, datetime], dict[str, str]]:
    """Load main lines from every tennis book the scrapers publish."""
    names: dict[str, str] = {}
    starts: dict[str, datetime] = {}
    opponents: dict[str, str] = {}
    quotes: list[BoardQuote] = []

    exchange_fetchers = (
        ("prophetx", fetch_latest_prophetx),
        ("novig", fetch_latest_novig),
    )
    for book, fetcher in exchange_fetchers:
        rows = fetcher("tennis", mains_only=True)
        _remember_names(names, rows)
        _remember_starts(starts, rows)
        _remember_opponents(opponents, rows)
        quotes.extend(
            _quotes_from_mains(
                book,
                _main_from_snapshot_rows(
                    rows,
                    player_field="player_name",
                    stat_field="stat_name",
                    canonicalize=canonical_tennis_stat_key,
                ),
                names,
            )
        )

    sportsbook_fetchers = (
        ("pinnacle", fetch_latest_pinnacle),
        ("draftkings", fetch_latest_draftkings),
        ("fanduel", fetch_latest_fanduel),
        ("kalshi", fetch_latest_kalshi),
        ("bovada", fetch_latest_bovada),
    )
    for book, fetcher in sportsbook_fetchers:
        rows = fetcher("tennis")
        _remember_names(names, rows)
        _remember_starts(starts, rows)
        _remember_opponents(opponents, rows)
        quotes.extend(
            _quotes_from_mains(
                book,
                _main_from_snapshot_rows(
                    rows,
                    player_field="player_name",
                    stat_field="market_type",
                    canonicalize=canonical_tennis_stat_key,
                ),
                names,
            )
        )

    prizepicks_rows = fetch_latest_prizepicks("tennis")
    _remember_names(names, prizepicks_rows)
    _remember_starts(starts, prizepicks_rows)
    _remember_opponents(opponents, prizepicks_rows)
    quotes.extend(_prizepicks_quotes(prizepicks_rows))

    underdog_rows = fetch_latest_underdog("tennis")
    _remember_names(names, underdog_rows)
    _remember_starts(starts, underdog_rows)
    _remember_opponents(opponents, underdog_rows)
    quotes.extend(_underdog_quotes(underdog_rows))
    return quotes, starts, opponents


async def get_tennis_prop_board(book: str | None = None) -> NbaPropBoardResponse:
    anchor_book = resolve_board_book(book)
    quotes, starts, opponents = await asyncio.to_thread(collect_board_quotes)
    clusters = [
        cluster
        for cluster in cluster_quotes(quotes)
        if any(quote.book == anchor_book for quote in cluster.quotes)
    ]
    try:
        context = await asyncio.to_thread(load_hit_context)
    except Exception as exc:
        logger.warning("tennis match logs unavailable: %s", exc)
        context = HitContext({}, {}, True)
    headshots = await headshots_by_player(cluster.player_name for cluster in clusters)
    now = datetime.now(timezone.utc)
    rows: list[NbaPropBoardRow] = []
    for cluster in clusters:
        if not prop_still_upcoming(
            start=starts.get(cluster.player_key),
            status=None,
            now=now,
            on_slate=True,
        ):
            continue
        opponent = opponents.get(cluster.player_key)
        games = context.current.get(cluster.player_key, [])
        history = context.h2h.get(cluster.player_key, [])
        for side in ("over", "under"):
            anchor, book_chips = _anchor_and_matches(cluster, side, anchor_book)
            if anchor is None:
                continue
            if context.unavailable:
                l5 = l10 = l15 = h2h = None
                snapshot: dict[str, Any] = {"hits": None, "games": []}
                against = None
            else:
                l5, l10, l15 = hit_rates(cluster.stat, side, cluster.line, games)
                h2h = h2h_rate(cluster.stat, side, cluster.line, history, opponent)
                snapshot = l10_snapshot(cluster.stat, side, cluster.line, games)
                against = h2h_count(cluster.stat, side, cluster.line, history, opponent)
            hits_l10 = snapshot.get("hits")
            rows.append(
                NbaPropBoardRow(
                    player_key=cluster.player_key,
                    player_name=cluster.player_name,
                    headshot_url=headshots.get(cluster.player_key),
                    opponent_abbrev=opponent,
                    stat=cluster.stat,
                    market_label=_market_label(side, cluster.line, cluster.stat),
                    side=side,
                    line=cluster.line,
                    game_start_at=starts.get(cluster.player_key),
                    anchor=anchor,
                    books=book_chips,
                    ip_pct=consensus_ip_pct(
                        [anchor.american, *[chip.american for chip in book_chips]]
                    ),
                    hit_l5=l5,
                    hit_l10=l10,
                    hit_l15=l15,
                    hit_h2h=h2h,
                    hits_l10=HitCount(**hits_l10) if isinstance(hits_l10, dict) else None,
                    hits_h2h=HitCount(**against) if isinstance(against, dict) else None,
                    last10=[
                        GameValue(**game)
                        for game in snapshot.get("games") or []
                        if game.get("value") is not None
                    ],
                )
            )
    rows.sort(key=_row_sort_key)
    return NbaPropBoardResponse(
        as_of=datetime.now(timezone.utc),
        warnings=["gamelogs_unavailable"] if context.unavailable else [],
        rows=rows,
    )


def _market_label(side: str, line: float, stat: str) -> str:
    return f"{side.title()} {line} {display_stat_label(stat)}"


def _remember_names(names: dict[str, str], rows: list[dict[str, Any]]) -> None:
    for row in rows:
        player = str(row.get("player_name") or "").strip()
        if player:
            names.setdefault(match_player_key(player), player)


def _remember_opponents(opponents: dict[str, str], rows: list[dict[str, Any]]) -> None:
    for row in rows:
        player_key = match_player_key(str(row.get("player_name") or ""))
        home = str(row.get("home_team") or "").strip()
        away = str(row.get("away_team") or "").strip()
        if not player_key or not home or not away or player_key in opponents:
            continue
        home_key = match_player_key(home)
        away_key = match_player_key(away)
        if player_key == home_key:
            opponents[player_key] = away
        elif player_key == away_key:
            opponents[player_key] = home


def _remember_starts(starts: dict[str, datetime], rows: list[dict[str, Any]]) -> None:
    for row in rows:
        player_key = match_player_key(str(row.get("player_name") or ""))
        start = _as_datetime(row.get("start_time"))
        if not player_key or start is None:
            continue
        current = starts.get(player_key)
        if current is None or start < current:
            starts[player_key] = start


def _quotes_from_mains(
    book: str,
    mains: MainLineIndex,
    names: dict[str, str],
) -> list[BoardQuote]:
    quotes: list[BoardQuote] = []
    for (player_key, stat), main in mains.items():
        name = names.get(player_key)
        if not player_key or not stat or not name:
            continue
        quotes.append(
            BoardQuote(
                player_name=name,
                player_key=player_key,
                stat=stat,
                line=round_line(main.line),
                book=book,
                over_american=main.over_american,
                under_american=main.under_american,
            )
        )
    return quotes


def _prizepicks_quotes(rows: list[dict[str, Any]]) -> list[BoardQuote]:
    quotes: list[BoardQuote] = []
    for row in rows:
        if str(row.get("odds_type") or "").lower() != "standard":
            continue
        player = str(row.get("player_name") or "").strip()
        stat = canonical_tennis_stat_key(str(row.get("stat_type") or ""))
        line = _parse_line(row.get("line_score"))
        player_key = match_player_key(player)
        if not player or stat is None or line is None or not player_key:
            continue
        quotes.append(
            BoardQuote(
                player_name=player,
                player_key=player_key,
                stat=stat,
                line=round_line(line),
                book="prizepicks",
                over_american=None,
                under_american=None,
            )
        )
    return quotes


def _underdog_quotes(rows: list[dict[str, Any]]) -> list[BoardQuote]:
    merged: dict[tuple[str, str, float], BoardQuote] = {}
    for row in rows:
        player = str(row.get("player_name") or "").strip()
        stat = canonical_tennis_stat_key(str(row.get("stat_name") or ""))
        side = str(row.get("side") or "").lower()
        line = _parse_line(row.get("line_score"))
        player_key = match_player_key(player)
        if (
            not player
            or stat is None
            or side not in _VALID_SIDES
            or line is None
            or not player_key
        ):
            continue
        rounded_line = round_line(line)
        key = (player_key, stat, rounded_line)
        existing = merged.get(key)
        over = existing.over_american if existing else None
        under = existing.under_american if existing else None
        american = _parse_american(row.get("american_price"))
        if side == "over":
            over = american
        else:
            under = american
        merged[key] = BoardQuote(
            player_name=existing.player_name if existing else player,
            player_key=player_key,
            stat=stat,
            line=rounded_line,
            book="underdog",
            over_american=over,
            under_american=under,
        )
    return list(merged.values())


def _parse_line(raw: Any) -> float | None:
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _side_american(quote: BoardQuote, side: Side) -> int | None:
    raw = quote.over_american if side == "over" else quote.under_american
    if raw is None and quote.book == "prizepicks":
        return PRIZEPICKS_AMERICAN
    return raw


def _chip_for_quote(quote: BoardQuote, side: Side) -> NbaPropBoardBookChip | None:
    american = _side_american(quote, side)
    if american is None:
        return None
    return NbaPropBoardBookChip(
        book=quote.book,
        american=american,
        url=quote.url,
        line=quote.line,
        over_american=_side_american(quote, "over"),
        under_american=_side_american(quote, "under"),
        devig_pct=None,
    )


def _anchor_and_matches(
    cluster: Cluster,
    side: Side,
    anchor_book: str,
) -> tuple[NbaPropBoardBookChip | None, list[NbaPropBoardBookChip]]:
    by_book = {quote.book: quote for quote in cluster.quotes}
    anchor_quote = by_book.get(anchor_book)
    if anchor_quote is None:
        return None, []
    anchor = _chip_for_quote(anchor_quote, side)
    if anchor is None:
        return None, []
    books: list[NbaPropBoardBookChip] = []
    for book in BOOK_CHIP_ORDER:
        if book == anchor_book:
            continue
        quote = by_book.get(book)
        if quote is None:
            continue
        chip = _chip_for_quote(quote, side)
        if chip is not None:
            books.append(chip)
    return anchor, books


def _row_sort_key(row: NbaPropBoardRow) -> tuple:
    start_key = (
        (1, datetime.max.replace(tzinfo=timezone.utc))
        if row.game_start_at is None
        else (0, row.game_start_at)
    )
    return (
        start_key,
        row.player_name.casefold(),
        row.stat,
        0 if row.side == "over" else 1,
        row.line,
    )
