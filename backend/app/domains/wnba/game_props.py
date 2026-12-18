from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from app.core.odds_snapshots import (
    fetch_latest_draftkings,
    fetch_latest_fanduel,
    fetch_latest_novig,
    fetch_latest_pinnacle,
    fetch_latest_prizepicks,
    fetch_latest_prophetx,
    fetch_latest_underdog,
)
from app.core.wnba_abbrevs import canonical_abbrev
from app.domains.betting.prop_stat_keys import (
    GAME_PROP_CATEGORY_ORDER,
    display_stat_label,
)
from app.domains.wnba.game_detail import get_game_detail, is_valid_espn_event_id
from app.domains.wnba.props import _build_board, _index_snapshot_rows
from app.domains.wnba.schemas_game_props import (
    WnbaGamePropBestQuote,
    WnbaGamePropCategory,
    WnbaGamePropPlayer,
    WnbaGamePropsResponse,
)
from app.providers.espn.wnba_roster import build_wnba_player_index, norm_player_name

logger = logging.getLogger(__name__)

SideIndex = dict[tuple[str, str, str, float], dict[str, Any]]

BOOK_PRIORITY: tuple[str, ...] = (
    "prophetx",
    "novig",
    "draftkings",
    "fanduel",
    "pinnacle",
)

_PRIORITY_RANK = {book: i for i, book in enumerate(BOOK_PRIORITY)}


def _line_key(line: float) -> float:
    return round(float(line), 2)


def _iso_now(now: datetime) -> str:
    return now.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _compose_error(existing: str | None, new: str) -> str:
    if not existing:
        return new
    parts = existing.split(",")
    if new in parts:
        return existing
    return f"{existing},{new}"


def pick_best_quote(candidates: list[tuple[str, int]]) -> WnbaGamePropBestQuote | None:
    if not candidates:
        return None
    best_book, best_american = max(
        candidates,
        key=lambda item: (item[1], -_PRIORITY_RANK.get(item[0], 999)),
    )
    return WnbaGamePropBestQuote(american=best_american, book=best_book)


def best_side_quote(
    indexes: dict[str, SideIndex],
    *,
    norm_player: str,
    stat_key: str,
    side: str,
    line: float,
) -> WnbaGamePropBestQuote | None:
    side_key = (norm_player, stat_key, side, _line_key(line))
    candidates: list[tuple[str, int]] = []
    for book in BOOK_PRIORITY:
        hit = indexes.get(book, {}).get(side_key)
        if not hit:
            continue
        american = hit.get("american")
        if american is None:
            continue
        try:
            candidates.append((book, int(american)))
        except (TypeError, ValueError):
            continue
    return pick_best_quote(candidates)


def group_game_prop_categories(
    players_by_stat: dict[str, list[WnbaGamePropPlayer]],
) -> list[WnbaGamePropCategory]:
    ordered: list[WnbaGamePropCategory] = []
    seen: set[str] = set()
    for stat in GAME_PROP_CATEGORY_ORDER:
        players = players_by_stat.get(stat)
        if not players:
            continue
        ordered.append(
            WnbaGamePropCategory(
                stat=stat,
                label=display_stat_label(stat),
                players=players,
            )
        )
        seen.add(stat)
    for stat, players in sorted(players_by_stat.items()):
        if stat in seen or not players:
            continue
        ordered.append(
            WnbaGamePropCategory(
                stat=stat,
                label=display_stat_label(stat),
                players=players,
            )
        )
    return ordered


async def get_wnba_props_for_game(*, espn_event_id: str, app: str) -> WnbaGamePropsResponse:
    """Assemble PrizePicks/Underdog lines for one game from scraper snapshots."""
    if app not in ("prizepicks", "underdog"):
        raise ValueError(f"unsupported app {app!r}")
    if not is_valid_espn_event_id(espn_event_id):
        raise LookupError(espn_event_id)

    detail = await get_game_detail(espn_event_id)
    away = canonical_abbrev(detail.away.abbrev)
    home = canonical_abbrev(detail.home.abbrev)
    game_teams = {away, home}
    now = datetime.now(timezone.utc)
    error: str | None = None

    if app == "prizepicks":
        dfs_rows = fetch_latest_prizepicks("wnba")
    else:
        dfs_rows = fetch_latest_underdog("wnba")
    board = _build_board(app, dfs_rows)

    indexes: dict[str, SideIndex] = {
        "prophetx": _index_snapshot_rows(
            fetch_latest_prophetx("wnba"),
            player_field="player_name",
            stat_field="stat_name",
        ),
        "novig": _index_snapshot_rows(
            fetch_latest_novig("wnba"),
            player_field="player_name",
            stat_field="stat_name",
        ),
        "pinnacle": _index_snapshot_rows(
            fetch_latest_pinnacle("wnba"),
            player_field="player_name",
            stat_field="market_type",
        ),
        "draftkings": _index_snapshot_rows(
            fetch_latest_draftkings("wnba"),
            player_field="player_name",
            stat_field="market_type",
        ),
        "fanduel": _index_snapshot_rows(
            fetch_latest_fanduel("wnba"),
            player_field="player_name",
            stat_field="market_type",
        ),
    }

    try:
        roster_index = await build_wnba_player_index()
    except Exception as exc:
        logger.warning("WNBA game props roster index unavailable: %s", exc)
        roster_index = {}
        error = _compose_error(error, "roster_unavailable")

    players_by_stat: dict[str, list[WnbaGamePropPlayer]] = {}
    for (norm_player, stat_key, line), bucket in board.items():
        entry = roster_index.get(norm_player_name(bucket["player_name"])) or {}
        team = canonical_abbrev(str(entry.get("team_abbrev") or ""))
        if team not in game_teams:
            continue
        over = best_side_quote(
            indexes,
            norm_player=norm_player,
            stat_key=stat_key,
            side="over",
            line=line,
        )
        under = best_side_quote(
            indexes,
            norm_player=norm_player,
            stat_key=stat_key,
            side="under",
            line=line,
        )
        player = WnbaGamePropPlayer(
            player_name=bucket["player_name"],
            team_abbrev=entry.get("team_abbrev"),
            headshot_url=entry.get("headshot_url"),
            line=float(line),
            over=over,
            under=under,
        )
        players_by_stat.setdefault(stat_key, []).append(player)

    for lst in players_by_stat.values():
        lst.sort(key=lambda p: p.player_name.casefold())

    return WnbaGamePropsResponse(
        as_of=_iso_now(now),
        app=app,
        espn_event_id=str(espn_event_id),
        away_abbrev=detail.away.abbrev,
        home_abbrev=detail.home.abbrev,
        categories=group_game_prop_categories(players_by_stat),
        error=error,
    )
