"""One function per scraper output shape.

PrizePicks, Underdog, DraftKings, FanDuel, Pinnacle, ProphetX, and Novig are
consumed after ``snapshot_rows`` has already flattened them. Kalshi, Bovada,
and the PrizePicks/Underdog team-line files are mapped from the snapshot JSON
those scrapers write. ``is_main`` stays ``None`` when the book did not flag a
main line; ``finalize_board`` fills it.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from src.odds.normalize.keys import slug
from src.odds.normalize.schema import BOOKS, NormalizedQuote

_OVER = frozenset({"over", "higher", "o"})
_UNDER = frozenset({"under", "lower", "u"})
_DIRECT = frozenset({"pick", "home", "away"})


def prizepicks_rows_to_quotes(rows: list[dict[str, Any]]) -> list[NormalizedQuote]:
    """One pick'em quote per projection. No American price."""
    quotes: list[NormalizedQuote] = []
    for row in rows:
        player = _text(row.get("player_name"))
        market = _text(row.get("stat_type"))
        line = _decimal(row.get("line_score"))
        scraped_at = _datetime(row.get("scraped_at"))
        if not player or not market or line is None or scraped_at is None:
            continue
        quotes.append(
            _quote(
                league=_league(row),
                kind="prop",
                book="prizepicks",
                market_raw=market,
                side="pick",
                pricing="pickem",
                scraped_at=scraped_at,
                subject_name=player,
                line=line,
                variant=_text(row.get("odds_type")) or "standard",
                line_updated_at=_datetime(row.get("line_updated_at")),
            )
        )
    return quotes


def underdog_rows_to_quotes(rows: list[dict[str, Any]]) -> list[NormalizedQuote]:
    quotes: list[NormalizedQuote] = []
    for row in rows:
        player = _text(row.get("player_name"))
        market = _text(row.get("stat_name"))
        line = _decimal(row.get("line_score"))
        side = _side(row.get("side"))
        scraped_at = _datetime(row.get("scraped_at"))
        if not player or not market or line is None or side is None or scraped_at is None:
            continue
        quotes.append(
            _quote(
                league=_league(row),
                kind="prop",
                book="underdog",
                market_raw=market,
                side=side,
                pricing="dfs_multiplier",
                scraped_at=scraped_at,
                subject_name=player,
                line=line,
                price_american=_american(row.get("american_price")),
                payout_multiplier=_decimal(row.get("payout_multiplier")),
                line_updated_at=_datetime(row.get("line_updated_at")),
            )
        )
    return quotes


def sportsbook_rows_to_quotes(
    rows: list[dict[str, Any]],
    *,
    book: str,
) -> list[NormalizedQuote]:
    """DraftKings and FanDuel share the flattened pick shape."""
    _require_book(book)
    quotes: list[NormalizedQuote] = []
    for row in rows:
        player = _text(row.get("player_name"))
        market = _text(row.get("market_type"))
        line = _decimal(row.get("line_score"))
        side = _side(row.get("side"))
        scraped_at = _datetime(row.get("scraped_at"))
        if not player or not market or line is None or side is None or scraped_at is None:
            continue
        quotes.append(
            _quote(
                league=_league(row),
                kind="prop",
                book=book,
                market_raw=market,
                side=side,
                pricing="american",
                scraped_at=scraped_at,
                subject_name=player,
                line=line,
                price_american=_american(row.get("american_price")),
            )
        )
    return quotes


def pinnacle_prop_rows_to_quotes(rows: list[dict[str, Any]]) -> list[NormalizedQuote]:
    quotes: list[NormalizedQuote] = []
    for row in rows:
        player = _text(row.get("player_name"))
        market = _text(row.get("market_type"))
        line = _decimal(row.get("line_score"))
        side = _side(row.get("side"))
        scraped_at = _datetime(row.get("scraped_at"))
        if not player or not market or line is None or side is None or scraped_at is None:
            continue
        quotes.append(
            _quote(
                league=_league(row),
                kind="prop",
                book="pinnacle",
                market_raw=market,
                side=side,
                pricing="american",
                scraped_at=scraped_at,
                subject_name=player,
                line=line,
                price_american=_american(row.get("american_price")),
            )
        )
    return quotes


def pinnacle_team_rows_to_quotes(rows: list[dict[str, Any]]) -> list[NormalizedQuote]:
    quotes: list[NormalizedQuote] = []
    for row in rows:
        market = _text(row.get("market_type"))
        side = _side(row.get("side"))
        scraped_at = _datetime(row.get("scraped_at"))
        if not market or side is None or scraped_at is None:
            continue
        market, subject = _total_identity(market, side, row.get("team"))
        quotes.append(
            _quote(
                league=_league(row),
                kind="game",
                book="pinnacle",
                market_raw=market,
                side=side,
                pricing="american",
                scraped_at=scraped_at,
                book_event_id=_text(row.get("matchup_id")),
                start_time=_datetime(row.get("start_time")),
                home_team=_text(row.get("home_team")),
                away_team=_text(row.get("away_team")),
                period=_period(row.get("period")),
                subject_name=subject,
                team=subject,
                line=_decimal(row.get("points")),
                is_main=not bool(row.get("is_alternate", False)),
                price_american=_american(row.get("american_price")),
                price_decimal=_decimal(row.get("decimal_price")),
            )
        )
    return quotes


def exchange_prop_rows_to_quotes(
    rows: list[dict[str, Any]],
    *,
    book: str,
) -> list[NormalizedQuote]:
    """ProphetX and Novig props share the flattened row."""
    _require_book(book)
    quotes: list[NormalizedQuote] = []
    for row in rows:
        player = _text(row.get("player_name"))
        market = _text(row.get("stat_name"))
        line = _decimal(row.get("line_score"))
        side = _side(row.get("side"))
        scraped_at = _datetime(row.get("scraped_at"))
        if not player or not market or line is None or side is None or scraped_at is None:
            continue
        quotes.append(
            _quote(
                league=_league(row),
                kind="prop",
                book=book,
                market_raw=market,
                side=side,
                pricing="exchange",
                scraped_at=scraped_at,
                book_event_id=_text(row.get("event_id")),
                start_time=_datetime(row.get("start_time")),
                home_team=_text(row.get("home_team")),
                away_team=_text(row.get("away_team")),
                subject_name=player,
                line=line,
                is_main=_flag(row.get("is_main")),
                price_american=_american(row.get("american_price")),
                stake=_decimal(row.get("stake")),
            )
        )
    return quotes


def exchange_team_rows_to_quotes(
    rows: list[dict[str, Any]],
    *,
    book: str,
) -> list[NormalizedQuote]:
    _require_book(book)
    quotes: list[NormalizedQuote] = []
    for row in rows:
        market = _text(row.get("market_type"))
        side = _side(row.get("side"))
        scraped_at = _datetime(row.get("scraped_at"))
        if not market or side is None or scraped_at is None:
            continue
        market, subject = _total_identity(market, side, row.get("team"))
        quotes.append(
            _quote(
                league=_league(row),
                kind="game",
                book=book,
                market_raw=market,
                side=side,
                pricing="exchange",
                scraped_at=scraped_at,
                book_event_id=_text(row.get("event_id")),
                start_time=_datetime(row.get("start_time")),
                home_team=_text(row.get("home_team")),
                away_team=_text(row.get("away_team")),
                subject_name=subject,
                team=subject,
                line=_decimal(row.get("points")),
                price_american=_american(row.get("american_price")),
                stake=_decimal(row.get("stake")),
            )
        )
    return quotes


def kalshi_props_to_quotes(
    games: list[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
    book: str = "kalshi",
) -> list[NormalizedQuote]:
    quotes: list[NormalizedQuote] = []
    for game in games:
        if not isinstance(game, dict):
            continue
        away, home = _listed_teams(game)
        event_id = _text(game.get("event_id"))
        start = _datetime(game.get("scheduled"))
        for prop in game.get("props") or []:
            if not isinstance(prop, dict):
                continue
            player = _text(prop.get("player"))
            market = _text(prop.get("stat"))
            line = _decimal(prop.get("line"))
            if not player or not market or line is None:
                continue
            for side in ("over", "under"):
                payload = prop.get(side)
                if not isinstance(payload, dict):
                    continue
                quotes.append(
                    _quote(
                        league=league.lower(),
                        kind="prop",
                        book=book,
                        market_raw=market,
                        side=side,
                        pricing="probability",
                        scraped_at=scraped_at,
                        book_event_id=event_id,
                        start_time=start,
                        home_team=home,
                        away_team=away,
                        subject_name=player,
                        line=line,
                        is_main=_flag(prop.get("is_main")),
                        price_american=_american(payload.get("american")),
                        price_prob=_decimal(payload.get("ask")),
                        stake=_decimal(payload.get("stake")),
                    )
                )
    return quotes


def polymarket_props_to_quotes(
    games: list[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    return kalshi_props_to_quotes(
        games, league=league, scraped_at=scraped_at, book="polymarket"
    )


def polymarket_team_to_quotes(
    games: list[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    return kalshi_team_to_quotes(
        games, league=league, scraped_at=scraped_at, book="polymarket"
    )


def kalshi_team_to_quotes(
    games: list[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
    book: str = "kalshi",
) -> list[NormalizedQuote]:
    quotes: list[NormalizedQuote] = []
    for game in games:
        if not isinstance(game, dict):
            continue
        away, home = _listed_teams(game)
        event_id = _text(game.get("event_id"))
        start = _datetime(game.get("scheduled"))
        markets = game.get("team_markets") or {}
        if not isinstance(markets, dict):
            continue
        for market_name, sides in markets.items():
            if not isinstance(sides, list):
                continue
            for row in sides:
                if not isinstance(row, dict):
                    continue
                built = _kalshi_team_side(row, away=away, home=home)
                if built is None:
                    continue
                side, subject = built
                market, subject = _total_identity(
                    _set_unit_market(str(market_name), row.get("unit")),
                    side,
                    subject or row.get("name"),
                )
                quotes.append(
                    _quote(
                        league=league.lower(),
                        kind="game",
                        book=book,
                        market_raw=market,
                        side=side,
                        pricing="probability",
                        scraped_at=scraped_at,
                        book_event_id=event_id,
                        start_time=start,
                        home_team=home,
                        away_team=away,
                        subject_name=subject,
                        team=subject,
                        line=_decimal(row.get("line")),
                        price_american=_american(row.get("american")),
                        price_prob=_decimal(row.get("ask")),
                        stake=_decimal(row.get("stake")),
                    )
                )
    return quotes


def bovada_props_to_quotes(
    games: list[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    quotes: list[NormalizedQuote] = []
    for game in games:
        if not isinstance(game, dict):
            continue
        away, home = _participant_teams(game)
        event_id = _text(game.get("event_id"))
        start = _datetime(game.get("start_time"))
        for prop in game.get("props") or []:
            if not isinstance(prop, dict):
                continue
            player = _text(prop.get("player"))
            market = _text(prop.get("stat"))
            line = _decimal(prop.get("line"))
            if not player or not market or line is None:
                continue
            for side in ("over", "under"):
                american = _american(prop.get(f"american_{side}"))
                decimal = _decimal(prop.get(f"decimal_{side}"))
                if american is None and decimal is None:
                    continue
                quotes.append(
                    _quote(
                        league=league.lower(),
                        kind="prop",
                        book="bovada",
                        market_raw=market,
                        side=side,
                        pricing="american",
                        scraped_at=scraped_at,
                        book_event_id=event_id,
                        start_time=start,
                        home_team=home,
                        away_team=away,
                        subject_name=player,
                        line=line,
                        price_american=american,
                        price_decimal=decimal,
                    )
                )
    return quotes


def bovada_team_to_quotes(
    games: list[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    quotes: list[NormalizedQuote] = []
    for game in games:
        if not isinstance(game, dict):
            continue
        away, home = _participant_teams(game)
        event_id = _text(game.get("event_id"))
        start = _datetime(game.get("start_time"))
        markets = game.get("team_markets") or {}
        if not isinstance(markets, dict):
            continue
        for market_name, blocks in markets.items():
            if not isinstance(blocks, list):
                continue
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                period = _period(block.get("period"))
                for line_row in block.get("lines") or []:
                    if not isinstance(line_row, dict):
                        continue
                    side = _side(line_row.get("side"))
                    if side is None:
                        continue
                    market, subject = _total_identity(
                        str(market_name),
                        side,
                        line_row.get("team"),
                    )
                    quotes.append(
                        _quote(
                            league=league.lower(),
                            kind="game",
                            book="bovada",
                            market_raw=market,
                            side=side,
                            pricing="american",
                            scraped_at=scraped_at,
                            book_event_id=event_id,
                            start_time=start,
                            home_team=home,
                            away_team=away,
                            period=period,
                            subject_name=subject,
                            team=subject,
                            line=_decimal(line_row.get("points")),
                            price_american=_american(line_row.get("american")),
                            price_decimal=_decimal(line_row.get("decimal")),
                        )
                    )
    return quotes


def team_line_rows_to_quotes(
    game_lines: list[dict[str, Any]],
    *,
    book: str,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    """PrizePicks and Underdog full-game lines. ``side`` is a team name or over/under."""
    _require_book(book)
    quotes: list[NormalizedQuote] = []
    for row in game_lines:
        if not isinstance(row, dict):
            continue
        market = _text(row.get("market"))
        if not market:
            continue
        event_name = _text(row.get("event_name"))
        away, home = _split_at(event_name)
        built = _named_or_team_side(market, row.get("side"), away=away, home=home)
        if built is None:
            continue
        side, subject = built
        market, subject = _total_identity(market, side, subject or row.get("team"))
        quotes.append(
            _quote(
                league=league.lower(),
                kind="game",
                book=book,
                market_raw=market,
                side=side,
                pricing="american",
                scraped_at=scraped_at,
                book_event_id=event_name,
                start_time=_datetime(row.get("start_time")),
                home_team=home,
                away_team=away,
                subject_name=subject,
                team=subject,
                line=_decimal(row.get("line")),
                price_american=_american(row.get("american")),
            )
        )
    return quotes


def _quote(**fields: Any) -> NormalizedQuote:
    return NormalizedQuote(**fields)


def _require_book(book: str) -> None:
    if book not in BOOKS:
        raise ValueError(f"unknown book {book!r}")


def _league(row: dict[str, Any]) -> str:
    return str(row.get("league") or "").strip().lower()


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _period(value: Any) -> str | None:
    # Integer 0 is a full-game period, not a missing one.
    if value is None or value == "":
        return None
    return str(value)


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        dec = Decimal(str(value))
    except Exception:
        return None
    if not dec.is_finite():
        return None
    return dec


def _american(value: Any) -> int | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    # Parquet and JSON turn -110 into -110.0. A fractional price is not American.
    if isinstance(value, float):
        if not value.is_integer():
            return None
        return int(value)
    text = str(value).strip().replace("+", "")
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _side(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in _OVER:
        return "over"
    if text in _UNDER:
        return "under"
    if text in _DIRECT:
        return text
    return None


def _flag(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def _real_team(team: Any) -> str | None:
    """A competitor name. ``Over 220.5`` is a total label, not a team."""
    text = _text(team)
    if text is None:
        return None
    if text.lower().startswith(("over", "under")):
        return None
    return text


def _set_unit_market(market: str, unit: Any) -> str:
    """Tennis set handicaps must not ingest as games spreads or totals."""
    if str(unit or "").strip().lower() not in {"set", "sets"}:
        return market
    key = slug(market)
    if key == "spread":
        return "set_spread"
    if key == "total":
        return "total_sets"
    return market


def _total_identity(market: str, side: str, team: Any) -> tuple[str, str | None]:
    """Game totals key on the number. Team totals key on the team too.

    Both show up as over/under. A team name on the row is what makes it a
    team total; without one, two clubs at 110.5 would share a quote key.
    """
    name = _real_team(team)
    if side in {"over", "under"} and name and slug(market) in {"total", "team_total"}:
        return "team_total", name
    if side in {"over", "under", "pick"}:
        return market, None
    return market, _text(team)


_VS = (" vs. ", " vs ", " v ")


def _split_at(event_name: str | None) -> tuple[str | None, str | None]:
    if not event_name:
        return None, None
    if " @ " in event_name:
        away, home = event_name.split(" @ ", 1)
        return away.strip() or None, home.strip() or None
    lowered = event_name.casefold()
    for token in _VS:
        index = lowered.find(token)
        if index == -1:
            continue
        away = event_name[:index].strip()
        home = event_name[index + len(token) :].strip()
        return away or None, home or None
    return None, None


def _listed_teams(game: dict[str, Any]) -> tuple[str | None, str | None]:
    """Kalshi does not label home. The first listed competitor is stored as away.

    The title is ``A vs B`` in board order. Moneyline and spread still need a
    home/away side, and the team name is what makes the quote key unique.
    """
    titled = _split_at(_text(game.get("name")))
    if titled != (None, None):
        return titled
    competitors = game.get("competitors") or []
    names: list[tuple[int, str]] = []
    for index, competitor in enumerate(competitors):
        if not isinstance(competitor, dict):
            continue
        name = _text(competitor.get("name"))
        if not name:
            continue
        seq = competitor.get("seq")
        order = seq if isinstance(seq, int) else index
        names.append((order, name))
    names.sort(key=lambda item: item[0])
    if len(names) < 2:
        return None, None
    return names[0][1], names[1][1]


def _participant_teams(game: dict[str, Any]) -> tuple[str | None, str | None]:
    """Bovada follows the Pinnacle contract: participants[0] is away."""
    names: list[str] = []
    for participant in game.get("participants") or []:
        if isinstance(participant, str):
            text = participant.strip()
        elif isinstance(participant, dict):
            text = _text(participant.get("name") or participant.get("description")) or ""
        else:
            text = ""
        if text:
            names.append(text)
    if len(names) < 2:
        return None, None
    return names[0], names[1]


def _kalshi_team_side(
    row: dict[str, Any],
    *,
    away: str | None,
    home: str | None,
) -> tuple[str, str | None] | None:
    name = _text(row.get("name"))
    if not name:
        return None
    labeled = _side(name.split()[0]) if name.lower().startswith(("over", "under")) else None
    if labeled in {"over", "under"}:
        return labeled, None
    matched = _match_team(name, away=away, home=home)
    if matched is None:
        return None
    return matched, name


def _named_or_team_side(
    market: str,
    raw_side: Any,
    *,
    away: str | None,
    home: str | None,
) -> tuple[str, str | None] | None:
    text = _text(raw_side)
    if text is None:
        return None
    labeled = _side(text)
    if market in {"total", "team_total"} or labeled in {"over", "under"}:
        if labeled not in {"over", "under"}:
            return None
        return labeled, None
    if labeled in {"home", "away"}:
        subject = home if labeled == "home" else away
        return labeled, subject
    matched = _match_team(text, away=away, home=home)
    if matched is None:
        return None
    return matched, text


def _match_team(name: str, *, away: str | None, home: str | None) -> str | None:
    token = name.casefold()
    if home and token == home.casefold():
        return "home"
    if away and token == away.casefold():
        return "away"
    return None
