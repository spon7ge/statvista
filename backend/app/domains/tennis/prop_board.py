"""Assemble GET /api/tennis/props/board from the books the tennis scrapers publish.

L5, L10, and L15 use this season's Tennis My Life matches. H2H uses every
archived meeting with the upcoming opponent. A listed start time still drops
props after the match starts; rows with no start stay on the board.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.core.odds_snapshots import (
    fetch_latest_bovada,
    fetch_latest_draftkings,
    fetch_latest_fanduel,
    fetch_latest_game,
    fetch_latest_kalshi,
    fetch_latest_novig,
    fetch_latest_pinnacle,
    fetch_latest_polymarket,
    fetch_latest_prizepicks,
    fetch_latest_prophetx,
    fetch_latest_underdog,
)
from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.pregame_props import prop_still_upcoming
from app.domains.nba.prop_board_cluster import (
    BOOK_CHIP_ORDER,
    consensus_ip_pct,
    devig_pct_for_side,
    round_line,
)
from app.domains.nba.prop_board_mains import (
    MainLineIndex,
    _as_datetime,
    _main_from_snapshot_rows,
    _parse_american,
)
from app.domains.tennis.prop_board_form import (
    HitContext,
    h2h_count,
    h2h_rate,
    hit_rates,
    l10_snapshot,
    load_hit_context,
)
from app.domains.tennis.prop_stat_keys import (
    canonical_tennis_game_market,
    canonical_tennis_stat_key,
)
from app.domains.tennis.schemas_prop_board import (
    GameValue,
    HitCount,
    TennisBoardQuote,
    TennisPropBoardBookChip,
    TennisPropBoardResponse,
    TennisPropBoardRow,
)
from app.providers.espn.tennis_headshots import headshots_by_player

logger = logging.getLogger(__name__)

PRIZEPICKS_AMERICAN = -137
_VALID_SIDES: tuple[str, ...] = ("over", "under")
_BOARD_STATS = frozenset({"moneyline", "games_spread", "total_games", "games_won"})
_DFS_BOOKS = frozenset({"prizepicks", "underdog"})


class UnknownBoardBookError(ValueError):
    """Raised when ``book`` is not one of the tennis board's books."""


@dataclass(frozen=True)
class TennisCluster:
    player_name: str
    player_key: str
    stat: str
    line: float | None
    side: str
    quotes: tuple[TennisBoardQuote, ...]


def resolve_board_book(book: str | None) -> str:
    if book is None:
        return "draftkings"
    if book not in BOOK_CHIP_ORDER:
        raise UnknownBoardBookError(book)
    return book


def collect_board_quotes() -> tuple[list[TennisBoardQuote], dict[str, datetime], dict[str, str]]:
    """Load match markets and games-won props from every tennis book."""
    names: dict[str, str] = {}
    starts: dict[str, datetime] = {}
    opponents: dict[str, str] = {}
    quotes: list[TennisBoardQuote] = []

    for book in BOOK_CHIP_ORDER:
        rows = fetch_latest_game(book, "tennis")
        _remember_game_rows(names, starts, opponents, rows)
        quotes.extend(_quotes_from_game_rows(book, rows, names))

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
                opponents,
                starts,
            )
        )

    sportsbook_fetchers = (
        ("pinnacle", fetch_latest_pinnacle),
        ("draftkings", fetch_latest_draftkings),
        ("fanduel", fetch_latest_fanduel),
        ("kalshi", fetch_latest_kalshi),
        ("polymarket", fetch_latest_polymarket),
        ("bovada", fetch_latest_bovada),
    )
    for book, fetcher in sportsbook_fetchers:
        rows = (
            fetcher("tennis", mains_only=True)
            if book == "polymarket"
            else fetcher("tennis")
        )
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
                opponents,
                starts,
            )
        )

    prizepicks_rows = fetch_latest_prizepicks("tennis")
    _remember_names(names, prizepicks_rows)
    _remember_starts(starts, prizepicks_rows)
    _remember_opponents(opponents, prizepicks_rows)
    quotes.extend(_prizepicks_quotes(prizepicks_rows, opponents, starts))

    underdog_rows = fetch_latest_underdog("tennis")
    _remember_names(names, underdog_rows)
    _remember_starts(starts, underdog_rows)
    _remember_opponents(opponents, underdog_rows)
    quotes.extend(_underdog_quotes(underdog_rows, opponents, starts))
    return quotes, starts, opponents


async def get_tennis_prop_board(book: str | None = None) -> TennisPropBoardResponse:
    anchor_book = resolve_board_book(book)
    quotes, starts, opponents = await asyncio.to_thread(collect_board_quotes)
    clusters = [
        cluster
        for cluster in cluster_tennis_quotes(quotes)
        if cluster.stat in _BOARD_STATS
        and any(quote.book == anchor_book for quote in cluster.quotes)
    ]
    try:
        context = await asyncio.to_thread(load_hit_context)
    except Exception as exc:
        logger.warning("tennis match logs unavailable: %s", exc)
        context = HitContext({}, {}, True)
    headshots = await headshots_by_player(cluster.player_name for cluster in clusters)
    now = datetime.now(timezone.utc)
    rows: list[TennisPropBoardRow] = []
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
        anchor, book_chips = _anchor_and_matches(cluster, anchor_book)
        if anchor is None:
            continue
        hit_line = 0.0 if cluster.line is None else cluster.line
        if context.unavailable:
            l5 = l10 = l15 = h2h = None
            snapshot: dict[str, Any] = {"hits": None, "games": []}
            against = None
        else:
            l5, l10, l15 = hit_rates(cluster.stat, cluster.side, hit_line, games)
            h2h = h2h_rate(cluster.stat, cluster.side, hit_line, history, opponent)
            snapshot = l10_snapshot(cluster.stat, cluster.side, hit_line, games)
            against = h2h_count(cluster.stat, cluster.side, hit_line, history, opponent)
        hits_l10 = snapshot.get("hits")
        rows.append(
            TennisPropBoardRow(
                player_key=cluster.player_key,
                player_name=cluster.player_name,
                headshot_url=headshots.get(cluster.player_key),
                opponent_abbrev=opponent,
                stat=cluster.stat,
                market_label=_market_label(cluster.side, cluster.line, cluster.stat),
                side=cluster.side,  # type: ignore[arg-type]
                line=cluster.line,
                game_start_at=starts.get(cluster.player_key),
                anchor=anchor,
                books=book_chips,
                fair_pct=fair_pct_for_cluster(cluster, quotes),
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
    return TennisPropBoardResponse(
        as_of=datetime.now(timezone.utc),
        warnings=["gamelogs_unavailable"] if context.unavailable else [],
        rows=rows,
    )


def cluster_tennis_quotes(quotes: list[TennisBoardQuote]) -> list[TennisCluster]:
    buckets: dict[tuple[str, str, float | None, str], list[TennisBoardQuote]] = {}
    names: dict[tuple[str, str, float | None, str], str] = {}
    for quote in quotes:
        line = None if quote.line is None else round_line(quote.line)
        key = (quote.player_key, quote.stat, line, quote.side)
        buckets.setdefault(key, []).append(quote)
        names.setdefault(key, quote.player_name)
    clusters: list[TennisCluster] = []
    for (player_key, stat, line, side), grouped_quotes in buckets.items():
        clusters.append(
            TennisCluster(
                player_name=names[(player_key, stat, line, side)],
                player_key=player_key,
                stat=stat,
                line=line,
                side=side,
                quotes=tuple(grouped_quotes),
            )
        )
    return clusters


def fair_pct_for_cluster(
    cluster: TennisCluster,
    quotes: list[TennisBoardQuote],
) -> int | None:
    """Average no-vig probability of this side, using the other side of each book.

    Totals pair over with under at the same line. Moneylines and spreads pair
    the opponent. A quote with no other side does not contribute.
    """
    index: dict[tuple[str, str, float | None, str, str], int] = {}
    for quote in quotes:
        if quote.american is None:
            continue
        line = None if quote.line is None else round_line(quote.line)
        index[(quote.player_key, quote.stat, line, quote.side, quote.book)] = quote.american

    values: list[int] = []
    for quote in cluster.quotes:
        if quote.american is None:
            continue
        other_key = _opposite_quote_key(quote)
        if other_key is None:
            continue
        other = index.get((*other_key, quote.book))
        fair = devig_pct_for_side(quote.american, other, "over")
        if fair is not None:
            values.append(fair)
    if not values:
        return None
    return int(round(sum(values) / len(values)))


def _opposite_quote_key(
    quote: TennisBoardQuote,
) -> tuple[str, str, float | None, str] | None:
    line = None if quote.line is None else round_line(quote.line)
    if quote.side == "over":
        return (quote.player_key, quote.stat, line, "under")
    if quote.side == "under":
        return (quote.player_key, quote.stat, line, "over")
    opponent_key = match_player_key(quote.opponent or "")
    if not opponent_key:
        return None
    if quote.side == "win":
        return (opponent_key, quote.stat, None, "win")
    if quote.side == "cover" and line is not None:
        return (opponent_key, quote.stat, round_line(-line), "cover")
    return None


def _market_label(side: str, line: float | None, stat: str) -> str:
    if stat == "moneyline":
        return "Moneyline"
    if stat == "games_spread":
        signed = f"{line:+g}" if line is not None else ""
        return f"Games {signed}".strip()
    prefix = side.title()
    shown = "" if line is None else f" {line:g}"
    noun = "Total Games" if stat == "total_games" else "Games Won"
    return f"{prefix}{shown} {noun}"


def _keep_prop(book: str, stat: str | None) -> bool:
    if stat == "games_won":
        return True
    return stat == "total_games" and book in _DFS_BOOKS


def _is_set_market(row: dict[str, Any]) -> bool:
    """Drop set-unit markets even when a book stores them as spread/total."""
    unit = str(row.get("unit") or "").strip().lower()
    if unit in {"set", "sets"}:
        return True
    period = str(row.get("period") or "").strip().upper()
    if period in {"S1", "S2", "S3", "S4", "S5"}:
        return True
    text = " ".join(
        str(row.get(field) or "")
        for field in (
            "market_type",
            "market",
            "sports_market_type",
            "question",
            "stat_name",
        )
    ).lower()
    return any(
        marker in text
        for marker in (
            "set_spread",
            "set spread",
            "set_handicap",
            "set handicap",
            "total_sets",
            "total sets",
            "set_totals",
            "sets_won",
            "sets won",
        )
    )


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


def _remember_game_rows(
    names: dict[str, str],
    starts: dict[str, datetime],
    opponents: dict[str, str],
    rows: list[dict[str, Any]],
) -> None:
    for row in rows:
        home = str(row.get("home_team") or "").strip()
        away = str(row.get("away_team") or "").strip()
        start = _as_datetime(row.get("start_time"))
        for player, opponent in ((home, away), (away, home)):
            if not player:
                continue
            player_key = match_player_key(player)
            if not player_key:
                continue
            names.setdefault(player_key, player)
            if opponent:
                opponents.setdefault(player_key, opponent)
            if start is None:
                continue
            current = starts.get(player_key)
            if current is None or start < current:
                starts[player_key] = start


def _quotes_from_game_rows(
    book: str,
    rows: list[dict[str, Any]],
    names: dict[str, str],
) -> list[TennisBoardQuote]:
    quotes: list[TennisBoardQuote] = []
    for row in rows:
        if _is_set_market(row):
            continue
        stat = canonical_tennis_game_market(str(row.get("market_type") or ""))
        if stat is None:
            continue
        start_time = _quote_start(row.get("start_time"))
        american = _parse_american(row.get("american_price"))
        if stat in {"moneyline", "games_spread"}:
            quote = _sided_game_quote(book, stat, row, names, american, start_time)
            if quote is not None:
                quotes.append(quote)
            continue
        quotes.extend(_total_game_quotes(book, row, names, american, start_time))
    return quotes


def _sided_game_quote(
    book: str,
    stat: str,
    row: dict[str, Any],
    names: dict[str, str],
    american: int | None,
    start_time: str | None,
) -> TennisBoardQuote | None:
    player, opponent = _game_player(row)
    player_key = match_player_key(player)
    if not player or not player_key:
        return None
    line = None if stat == "moneyline" else _parse_line(row.get("points"))
    if stat == "games_spread" and line is None:
        return None
    side = "win" if stat == "moneyline" else "cover"
    return TennisBoardQuote(
        player_name=names.get(player_key, player),
        player_key=player_key,
        stat=stat,
        line=None if line is None else round_line(line),
        book=book,
        side=side,
        american=american,
        opponent=opponent,
        start_time=start_time,
    )


def _total_game_quotes(
    book: str,
    row: dict[str, Any],
    names: dict[str, str],
    american: int | None,
    start_time: str | None,
) -> list[TennisBoardQuote]:
    side = str(row.get("side") or "").lower()
    line = _parse_line(row.get("points"))
    if side not in _VALID_SIDES or line is None:
        return []
    home = str(row.get("home_team") or "").strip()
    away = str(row.get("away_team") or "").strip()
    quotes: list[TennisBoardQuote] = []
    for player, opponent in ((away, home), (home, away)):
        player_key = match_player_key(player)
        if not player or not player_key:
            continue
        quotes.append(
            TennisBoardQuote(
                player_name=names.get(player_key, player),
                player_key=player_key,
                stat="total_games",
                line=round_line(line),
                book=book,
                side=side,
                american=american,
                opponent=opponent or None,
                start_time=start_time,
            )
        )
    return quotes


def _game_player(row: dict[str, Any]) -> tuple[str, str | None]:
    team = str(row.get("team") or "").strip()
    side = str(row.get("side") or "").lower()
    home = str(row.get("home_team") or "").strip()
    away = str(row.get("away_team") or "").strip()
    if team:
        player = team
    elif side == "home":
        player = home
    elif side == "away":
        player = away
    else:
        player = ""
    player_key = match_player_key(player)
    if player_key and player_key == match_player_key(home):
        return player, away or None
    if player_key and player_key == match_player_key(away):
        return player, home or None
    if side == "home":
        return player, away or None
    if side == "away":
        return player, home or None
    return player, None


def _quotes_from_mains(
    book: str,
    mains: MainLineIndex,
    names: dict[str, str],
    opponents: dict[str, str],
    starts: dict[str, datetime],
) -> list[TennisBoardQuote]:
    quotes: list[TennisBoardQuote] = []
    for (player_key, stat), main in mains.items():
        name = names.get(player_key)
        if not player_key or not _keep_prop(book, stat) or not name:
            continue
        start_time = _quote_start(starts.get(player_key))
        opponent = opponents.get(player_key)
        line = round_line(main.line)
        if main.over_american is not None:
            quotes.append(
                TennisBoardQuote(
                    player_name=name,
                    player_key=player_key,
                    stat=stat,
                    line=line,
                    book=book,
                    side="over",
                    american=main.over_american,
                    opponent=opponent,
                    start_time=start_time,
                )
            )
        if main.under_american is not None:
            quotes.append(
                TennisBoardQuote(
                    player_name=name,
                    player_key=player_key,
                    stat=stat,
                    line=line,
                    book=book,
                    side="under",
                    american=main.under_american,
                    opponent=opponent,
                    start_time=start_time,
                )
            )
    return quotes


def _prizepicks_quotes(
    rows: list[dict[str, Any]],
    opponents: dict[str, str],
    starts: dict[str, datetime],
) -> list[TennisBoardQuote]:
    quotes: list[TennisBoardQuote] = []
    for row in rows:
        if str(row.get("odds_type") or "").lower() != "standard":
            continue
        player = str(row.get("player_name") or "").strip()
        stat = canonical_tennis_stat_key(str(row.get("stat_type") or ""))
        line = _parse_line(row.get("line_score"))
        player_key = match_player_key(player)
        if not player or not _keep_prop("prizepicks", stat) or line is None or not player_key:
            continue
        start_time = _quote_start(row.get("start_time") or starts.get(player_key))
        opponent = opponents.get(player_key)
        rounded = round_line(line)
        for side in _VALID_SIDES:
            quotes.append(
                TennisBoardQuote(
                    player_name=player,
                    player_key=player_key,
                    stat=stat,
                    line=rounded,
                    book="prizepicks",
                    side=side,
                    american=None,
                    opponent=opponent,
                    start_time=start_time,
                )
            )
    return quotes


def _underdog_quotes(
    rows: list[dict[str, Any]],
    opponents: dict[str, str],
    starts: dict[str, datetime],
) -> list[TennisBoardQuote]:
    quotes: list[TennisBoardQuote] = []
    for row in rows:
        player = str(row.get("player_name") or "").strip()
        stat = canonical_tennis_stat_key(str(row.get("stat_name") or ""))
        side = str(row.get("side") or "").lower()
        line = _parse_line(row.get("line_score"))
        player_key = match_player_key(player)
        if (
            not player
            or not _keep_prop("underdog", stat)
            or side not in _VALID_SIDES
            or line is None
            or not player_key
        ):
            continue
        quotes.append(
            TennisBoardQuote(
                player_name=player,
                player_key=player_key,
                stat=stat,
                line=round_line(line),
                book="underdog",
                side=side,
                american=_parse_american(row.get("american_price")),
                opponent=opponents.get(player_key),
                start_time=_quote_start(row.get("start_time") or starts.get(player_key)),
            )
        )
    return quotes


def _parse_line(raw: Any) -> float | None:
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _quote_start(raw: Any) -> str | None:
    parsed = _as_datetime(raw)
    if parsed is None:
        return None if raw is None else str(raw)
    return parsed.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _side_american(quote: TennisBoardQuote) -> int | None:
    if quote.american is None and quote.book == "prizepicks":
        return PRIZEPICKS_AMERICAN
    return quote.american


def _chip_for_quote(quote: TennisBoardQuote) -> TennisPropBoardBookChip | None:
    american = _side_american(quote)
    if american is None:
        return None
    return TennisPropBoardBookChip(
        book=quote.book,
        american=american,
        url=None,
        line=quote.line,
        over_american=american if quote.side == "over" else None,
        under_american=american if quote.side == "under" else None,
        devig_pct=None,
    )


def _anchor_and_matches(
    cluster: TennisCluster,
    anchor_book: str,
) -> tuple[TennisPropBoardBookChip | None, list[TennisPropBoardBookChip]]:
    by_book = {quote.book: quote for quote in cluster.quotes}
    anchor_quote = by_book.get(anchor_book)
    if anchor_quote is None:
        return None, []
    anchor = _chip_for_quote(anchor_quote)
    if anchor is None:
        return None, []
    books: list[TennisPropBoardBookChip] = []
    for book in BOOK_CHIP_ORDER:
        if book == anchor_book:
            continue
        quote = by_book.get(book)
        if quote is None:
            continue
        chip = _chip_for_quote(quote)
        if chip is not None:
            books.append(chip)
    return anchor, books


def _row_sort_key(row: TennisPropBoardRow) -> tuple:
    start_key = (
        (1, datetime.max.replace(tzinfo=timezone.utc))
        if row.game_start_at is None
        else (0, row.game_start_at)
    )
    side_rank = {"win": 0, "cover": 1, "over": 2, "under": 3}.get(row.side, 9)
    line_rank = float("-inf") if row.line is None else row.line
    return (
        start_key,
        row.player_name.casefold(),
        row.stat,
        side_rank,
        line_rank,
    )
