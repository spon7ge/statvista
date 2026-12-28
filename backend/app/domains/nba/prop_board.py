"""Assemble GET /api/nba/props/board from the books the NBA scrapers publish."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from datetime import date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.core.odds_snapshots import (
    fetch_latest_book_prop,
    fetch_latest_bovada,
    fetch_latest_draftkings,
    fetch_latest_fanduel,
    fetch_latest_kalshi,
    fetch_latest_novig,
    fetch_latest_polymarket,
    fetch_latest_pinnacle,
    fetch_latest_prizepicks,
    fetch_latest_prophetx,
    fetch_latest_underdog,
)
from app.core.prop_pull_time import selected_book_pull_time, with_pull_time
from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.basketball_advanced_stats import canonical_nba_abbrev
from app.domains.betting.season_log_aggregates import allowed_table
from app.domains.betting.season_log_cache import (
    h2h_splits,
    load_season_logs,
    player_base_splits,
    read_cached_logs,
)
from app.domains.betting.season_ranks import load_season_ranks, player_entry
from app.domains.betting.pregame_props import (
    load_prop_slate,
    player_on_slate,
    prop_still_upcoming,
    slate_loaded,
)
from app.domains.betting.prop_stat_keys import (
    canonical_stat_key_from_pp,
    canonical_stat_key_from_ud,
    display_stat_label,
)
from app.domains.nba.prop_board_cluster import (
    NBA_BOOK_CHIP_ORDER as BOOK_CHIP_ORDER,
    BoardQuote,
    Cluster,
    cluster_quotes,
    consensus_fair_pct,
    consensus_ip_pct,
    round_line,
)
from app.domains.nba.prop_board_form import (
    h2h_count,
    h2h_rate,
    hit_rates,
    l10_form,
    opponent_abbrev_from_split,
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
from app.domains.nba.scoreboard import get_scoreboard_for_date, get_today_scoreboard
from app.providers.espn.nba_roster import get_nba_player_index, norm_player_name

logger = logging.getLogger(__name__)


class UnknownBoardBookError(ValueError):
    """Raised when ``book`` is not one of the NBA board's seven books."""


PRIZEPICKS_AMERICAN = -137
_VALID_SIDES: tuple[str, ...] = ("over", "under")
_QUOTE_TTL_SECONDS = 30.0
_ET = ZoneInfo("America/New_York")
PlayerCtx = dict[str, Any]
Enrichment = tuple[dict[str, PlayerCtx], list[str], set[str]]
_quote_cache: dict[str, tuple[float, list[Cluster]]] = {}


_BOARD_TTL_SECONDS = 30.0
_board_cache: dict[str, tuple[float, NbaPropBoardResponse]] = {}
_board_locks: dict[str, asyncio.Lock] = {}


def clear_board_quote_cache() -> None:
    _quote_cache.clear()
    _board_cache.clear()
    _board_locks.clear()


def _cached_clusters(anchor_book: str) -> list[Cluster]:
    now = time.monotonic()
    remembered = _quote_cache.get(anchor_book)
    if remembered is not None and now - remembered[0] < _QUOTE_TTL_SECONDS:
        return remembered[1]
    clusters = [
        cluster
        for cluster in cluster_quotes(collect_board_quotes())
        if any(quote.book == anchor_book for quote in cluster.quotes)
    ]
    _quote_cache[anchor_book] = (now, clusters)
    return clusters


def collect_board_quotes() -> list[BoardQuote]:
    """Load main lines from every NBA book the scrapers publish."""
    names: dict[str, str] = {}
    quotes: list[BoardQuote] = []

    exchange_fetchers = (
        ("prophetx", fetch_latest_prophetx),
        ("novig", fetch_latest_novig),
    )
    for book, fetcher in exchange_fetchers:
        rows = fetcher("nba", mains_only=True)
        _remember_names(names, rows)
        quotes.extend(
            with_pull_time(
                _quotes_from_mains(
                    book,
                    _main_from_snapshot_rows(
                        rows,
                        player_field="player_name",
                        stat_field="stat_name",
                    ),
                    names,
                ),
                rows,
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
            fetcher("nba", mains_only=True)
            if book == "polymarket"
            else fetcher("nba")
        )
        _remember_names(names, rows)
        quotes.extend(
            with_pull_time(
                _quotes_from_mains(
                    book,
                    _main_from_snapshot_rows(
                        rows,
                        player_field="player_name",
                        stat_field="market_type",
                    ),
                    names,
                ),
                rows,
            )
        )

    for book in ("hardrock", "fanatics", "betmgm", "betrivers", "thescore", "fliff", "bet365"):
        rows = fetch_latest_book_prop("nba", book)
        _remember_names(names, rows)
        quotes.extend(
            with_pull_time(
                _quotes_from_mains(
                    book,
                    _main_from_snapshot_rows(
                        rows,
                        player_field="player_name",
                        stat_field="market_type",
                    ),
                    names,
                ),
                rows,
            )
        )

    quotes.extend(_prizepicks_quotes(fetch_latest_prizepicks("nba")))
    quotes.extend(_underdog_quotes(fetch_latest_underdog("nba")))
    return quotes


async def load_enrichment(clusters: list[Cluster] | None = None) -> Enrichment:
    """Attach ESPN roster/scoreboard context and the daily season-log cache."""
    clusters = clusters or []
    if not clusters:
        return {}, [], set()

    players = {cluster.player_key: cluster.player_name for cluster in clusters}
    warnings: list[str] = []
    missing_person: set[str] = set()

    roster: dict[str, Any] = {}
    try:
        roster = await get_nba_player_index()
    except Exception as exc:
        logger.warning("NBA board roster enrichment skipped: %s", exc)

    game_by_team: dict[str, dict[str, Any]] = {}
    try:
        game_by_team = _game_index_from_scoreboard(
            await load_prop_slate(get_today_scoreboard, get_scoreboard_for_date)
        )
    except Exception as exc:
        logger.warning("NBA board scoreboard enrichment skipped: %s", exc)

    player_ctx = _player_context(players, roster, game_by_team)
    try:
        if await _attach_game_logs(player_ctx, players, missing_person):
            warnings.append("gamelogs_unavailable")
    except Exception as exc:
        logger.warning("NBA board game logs unavailable: %s", exc)
        warnings.append("gamelogs_unavailable")

    return player_ctx, warnings, missing_person


def resolve_board_book(book: str | None) -> str:
    if book is None:
        return "prizepicks"
    if book not in BOOK_CHIP_ORDER:
        raise UnknownBoardBookError(book)
    return book


async def get_nba_prop_board(
    book: str | None = None,
    game_id: str | None = None,
) -> NbaPropBoardResponse:
    anchor_book = resolve_board_book(book)
    board = _remembered_board(anchor_book)
    if board is None:
        async with _board_locks.setdefault(anchor_book, asyncio.Lock()):
            board = _remembered_board(anchor_book)
            if board is None:
                board = await _build_board(anchor_book)
                if board.rows and not board.warnings:
                    _board_cache[anchor_book] = (time.monotonic(), board)
    now = datetime.now(timezone.utc)
    rows = [
        row
        for row in board.rows
        if (game_id is None or row.game_id == game_id)
        and prop_still_upcoming(start=row.game_start_at, status=None, now=now)
    ]
    return NbaPropBoardResponse(
        as_of=board.as_of,
        odds_as_of=board.odds_as_of,
        warnings=list(board.warnings),
        rows=rows,
    )


def _remembered_board(anchor_book: str) -> NbaPropBoardResponse | None:
    remembered = _board_cache.get(anchor_book)
    if remembered is None or time.monotonic() - remembered[0] >= _BOARD_TTL_SECONDS:
        return None
    return remembered[1]


async def _build_board(anchor_book: str) -> NbaPropBoardResponse:
    try:
        clusters = await asyncio.to_thread(_cached_clusters, anchor_book)
    except Exception as exc:
        logger.warning("NBA board quotes unavailable: %s", exc)
        return NbaPropBoardResponse(
            as_of=datetime.now(timezone.utc),
            warnings=["odds_unavailable"],
            rows=[],
        )
    loaded = load_enrichment(clusters)
    if inspect.isawaitable(loaded):
        loaded = await loaded
    return await asyncio.to_thread(_board_response, anchor_book, clusters, *loaded)


def _board_response(
    anchor_book: str,
    clusters: list[Cluster],
    player_ctx: dict[str, PlayerCtx],
    warnings: list[str],
    missing_person: set[str],
) -> NbaPropBoardResponse:
    now = datetime.now(timezone.utc)
    known_slate = slate_loaded(player_ctx.values())
    ranks = load_season_ranks("nba")
    rank_players = ranks.get("players") if isinstance(ranks.get("players"), dict) else {}
    rank_teams = ranks.get("teams") if isinstance(ranks.get("teams"), dict) else {}
    try:
        team_rows = list(read_cached_logs("nba").get("team_base") or [])
    except Exception as exc:
        logger.warning("NBA board team logs unavailable: %s", exc)
        team_rows = []
    allowed_by_date: dict[str, dict[str, dict[str, Any]]] = {}
    dates_by_team = _dates_by_team(team_rows)
    rows: list[NbaPropBoardRow] = []
    for cluster in clusters:
        ctx = player_ctx.get(cluster.player_key) or {}
        if not prop_still_upcoming(
            start=ctx.get("game_start_at"),
            status=ctx.get("game_status"),
            now=now,
            on_slate=True if not known_slate else player_on_slate(ctx),
        ):
            continue
        opponent = ctx.get("opponent_abbrev")
        splits = ctx.get("splits") or []
        splits_prev = ctx.get("splits_prev") or []
        skip_hits = cluster.player_key in missing_person
        for side in ("over", "under"):
            if skip_hits:
                l5 = l10 = l15 = h2h = None
            else:
                l5, l10, l15 = hit_rates(cluster.stat, side, cluster.line, splits)
                h2h = h2h_rate(
                    cluster.stat,
                    side,
                    cluster.line,
                    _h2h_games(ctx, splits, splits_prev),
                    opponent,
                )
            anchor, book_chips = _anchor_and_matches(cluster, side, anchor_book)
            if anchor is None:
                continue
            tip = _tip_date(ctx.get("game_start_at"))
            form = (
                {}
                if skip_hits
                else l10_form(
                    cluster.stat,
                    side,
                    cluster.line,
                    splits,
                    season_min=_minutes(player_entry(rank_players, cluster.player_name)),
                    team_dates=_team_dates(dates_by_team, ctx.get("team_abbrev")),
                    before=tip,
                )
            )
            hits_l10 = form.get("hits")
            hits_h2h = (
                None
                if skip_hits
                else h2h_count(
                    cluster.stat,
                    side,
                    cluster.line,
                    _h2h_games(ctx, splits, splits_prev),
                    opponent,
                )
            )
            def_rank, def_label, pace_rank, pace_label = _opponent_ranks(
                opponent,
                rank_teams,
                _allowed_on(team_rows, tip, allowed_by_date),
            )
            rows.append(
                NbaPropBoardRow(
                    player_key=cluster.player_key,
                    player_name=cluster.player_name,
                    headshot_url=ctx.get("headshot_url"),
                    team_abbrev=ctx.get("team_abbrev"),
                    opponent_abbrev=opponent,
                    home_away=ctx.get("home_away"),
                    stat=cluster.stat,
                    market_label=_market_label(side, cluster.line, cluster.stat),
                    side=side,
                    line=cluster.line,
                    game_id=ctx.get("game_id"),
                    game_start_at=ctx.get("game_start_at"),
                    anchor=anchor,
                    books=book_chips,
                    fair_pct=consensus_fair_pct(cluster, side),
                    ip_pct=consensus_ip_pct(
                        [anchor.american, *[chip.american for chip in book_chips]]
                    ),
                    opp_def_rank=def_rank,
                    opp_def_label=def_label,
                    opp_pace_rank=pace_rank,
                    opp_pace_label=pace_label,
                    hit_l5=l5,
                    hit_l10=l10,
                    hit_l15=l15,
                    hit_h2h=h2h,
                    hits_l10=HitCount(**hits_l10) if isinstance(hits_l10, dict) else None,
                    hits_h2h=HitCount(**hits_h2h) if isinstance(hits_h2h, dict) else None,
                    last10=[GameValue(**game) for game in form.get("games") or []],
                    season_avg=_season_avg(
                        cluster.stat, player_entry(rank_players, cluster.player_name)
                    ),
                    l10_avg=form.get("avg"),
                    l10_span_days=form.get("span_days"),
                    l10_missed=form.get("missed"),
                )
            )

    rows.sort(key=_row_sort_key)
    return NbaPropBoardResponse(
        as_of=datetime.now(timezone.utc),
        odds_as_of=selected_book_pull_time(clusters, anchor_book),
        warnings=warnings,
        rows=rows,
    )


def _market_label(side: str, line: float, stat: str) -> str:
    return f"{side.title()} {line} {display_stat_label(stat)}"


def _tip_date(start: Any) -> str | None:
    if not isinstance(start, datetime):
        return None
    aware = start if start.tzinfo is not None else start.replace(tzinfo=timezone.utc)
    return aware.astimezone(_ET).date().isoformat()


def _minutes(entry: Any) -> float | None:
    if not isinstance(entry, dict):
        return None
    return _float(entry.get("min"))


def _float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool) or raw == "":
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if value == value else None


def _dates_by_team(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    dates: dict[str, list[str]] = {}
    for row in rows:
        text = str(row.get("GAME_DATE") or "")[:10]
        if text:
            key = canonical_nba_abbrev(str(row.get("TEAM_ABBREVIATION") or ""))
            dates.setdefault(key, []).append(text)
    return dates


def _team_dates(dates: dict[str, list[str]], abbrev: Any) -> list[str]:
    if not isinstance(abbrev, str) or not abbrev:
        return []
    return dates.get(canonical_nba_abbrev(abbrev), [])


def _allowed_on(
    rows: list[dict[str, Any]],
    tip: str | None,
    cache: dict[str, dict[str, dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    key = tip or "9999-12-31"
    remembered = cache.get(key)
    if remembered is not None:
        return remembered
    try:
        before = date.fromisoformat(key)
    except ValueError:
        before = date.max
    built = allowed_table(rows, before=before)
    cache[key] = built
    return built


def _opponent_ranks(
    opponent: Any,
    teams: Any,
    allowed: dict[str, dict[str, Any]],
) -> tuple[int | None, str | None, int | None, str | None]:
    if not isinstance(opponent, str) or not opponent:
        return None, None, None, None
    key = canonical_nba_abbrev(opponent)
    defense = allowed.get(key) or {}
    def_rank = defense.get("pts_rank")
    team = teams.get(key) if isinstance(teams, dict) else None
    pace_rank = team.get("pace_rank") if isinstance(team, dict) else None
    def_rank = def_rank if isinstance(def_rank, int) and not isinstance(def_rank, bool) else None
    pace_rank = pace_rank if isinstance(pace_rank, int) and not isinstance(pace_rank, bool) else None
    def_label = f"{_ordinal(def_rank)} {key}" if def_rank is not None else None
    pace_label = f"{_ordinal(pace_rank)} {key}" if pace_rank is not None else None
    return def_rank, def_label, pace_rank, pace_label


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _season_avg(stat: str, entry: Any) -> float | None:
    if not isinstance(entry, dict):
        return None
    direct = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m"}
    combos = {
        "pts_rebs": ("pts", "reb"),
        "pts_asts": ("pts", "ast"),
        "rebs_asts": ("reb", "ast"),
        "pts_rebs_asts": ("pts", "reb", "ast"),
    }
    field = direct.get(stat)
    if field is not None:
        return _float(entry.get(field))
    parts = combos.get(stat)
    if parts is None:
        return None
    numbers = [_float(entry.get(part)) for part in parts]
    if any(number is None for number in numbers):
        return None
    return round(sum(number for number in numbers if number is not None), 1)


def _remember_names(names: dict[str, str], rows: list[dict[str, Any]]) -> None:
    for row in rows:
        player = str(row.get("player_name") or "").strip()
        if player:
            names.setdefault(match_player_key(player), player)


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
        stat = canonical_stat_key_from_pp(str(row.get("stat_type") or "").strip())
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
    return with_pull_time(quotes, rows)


def _underdog_quotes(rows: list[dict[str, Any]]) -> list[BoardQuote]:
    merged: dict[tuple[str, str, float], BoardQuote] = {}
    for row in rows:
        player = str(row.get("player_name") or "").strip()
        stat = canonical_stat_key_from_ud(str(row.get("stat_name") or "").strip())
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
    return with_pull_time(list(merged.values()), rows)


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


def _chip_for_quote(
    quote: BoardQuote,
    side: Side,
) -> NbaPropBoardBookChip | None:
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


def _player_context(
    players: dict[str, str],
    roster: dict[str, Any],
    game_by_team: dict[str, dict[str, Any]],
) -> dict[str, PlayerCtx]:
    out: dict[str, PlayerCtx] = {}
    for player_key, player_name in players.items():
        entry = roster.get(norm_player_name(player_name)) or roster.get(player_key)
        team = (
            str(entry.get("team_abbrev") or "").strip().upper()
            if entry
            else ""
        )
        game = game_by_team.get(team) if team else None
        out[player_key] = {
            "team_abbrev": team or None,
            "headshot_url": None if not entry else entry.get("headshot_url"),
            "opponent_abbrev": None if game is None else game.get("opponent_abbrev"),
            "home_away": None if game is None else game.get("home_away"),
            "game_id": None if game is None else game.get("game_id"),
            "game_start_at": None if game is None else game.get("game_start_at"),
            "game_status": None if game is None else game.get("game_status"),
            "splits": [],
            "splits_prev": [],
        }
    return out


def _game_index_from_scoreboard(board: Any) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for game in getattr(board, "games", []) or []:
        home = str(getattr(getattr(game, "home", None), "abbrev", "")).upper()
        away = str(getattr(getattr(game, "away", None), "abbrev", "")).upper()
        start = _as_datetime(getattr(game, "start_time_et", None))
        status = getattr(game, "status", None)
        game_id = str(
            getattr(game, "espn_event_id", None) or getattr(game, "id", None) or ""
        ).strip() or None
        if home:
            out[home] = {
                "opponent_abbrev": away or None,
                "game_id": game_id,
                "game_start_at": start,
                "game_status": status,
                "home_away": "home",
            }
        if away:
            out[away] = {
                "opponent_abbrev": home or None,
                "game_id": game_id,
                "game_start_at": start,
                "game_status": status,
                "home_away": "away",
            }
    return out


def _stamp_opponent_abbrev(
    splits: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    stamped: list[dict[str, Any]] = []
    for split in splits:
        row = dict(split)
        opponent = opponent_abbrev_from_split(row)
        if opponent:
            row["opponent_abbrev"] = opponent
        stamped.append(row)
    return stamped


def stats_player_id_index(rows: list[dict[str, Any]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in rows:
        name = str(
            row.get("PLAYER_NAME")
            or row.get("DISPLAY_FIRST_LAST")
            or row.get("PLAYER")
            or ""
        ).strip()
        player_id = str(row.get("PLAYER_ID") or row.get("PERSON_ID") or "").strip()
        if name and player_id:
            out.setdefault(match_player_key(name), player_id)
    return out


async def _attach_game_logs(
    player_ctx: dict[str, PlayerCtx],
    players: dict[str, str],
    missing_person: set[str],
) -> bool:
    """Fill splits from the daily season-log cache. True when that cache is empty."""
    try:
        logs = await load_season_logs("nba")
    except Exception as exc:
        logger.warning("NBA board season logs unavailable: %s", exc)
        return True
    if not logs.get("player_base"):
        return True
    for player_key, player_name in players.items():
        splits = player_base_splits(logs, player_name)
        if not splits:
            missing_person.add(player_key)
            continue
        ctx = player_ctx.setdefault(player_key, {})
        ctx["splits"] = _stamp_opponent_abbrev(splits)
        ctx["h2h_splits"] = _stamp_opponent_abbrev(h2h_splits(logs, player_name))
        ctx["splits_prev"] = []
    return False


def _h2h_games(
    ctx: PlayerCtx,
    splits: list[dict[str, Any]],
    splits_prev: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if "h2h_splits" in ctx:
        return list(ctx["h2h_splits"] or [])
    return [
        row for row in splits if row.get("SEASON_TYPE") != "Pre Season"
    ] + splits_prev
