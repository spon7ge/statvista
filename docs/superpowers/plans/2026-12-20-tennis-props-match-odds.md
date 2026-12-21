# Tennis Props Match Odds Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show tennis match moneylines, games spreads, total games, and games won on `/tennis/prop_picks`, defaulting to DraftKings.

**Architecture:** Enable tennis ingest, publish each book's tennis game lines, and rebuild the tennis props board from game quotes plus games-won props. Tennis gets its own board schema so NBA over/under rows stay unchanged. Hit rates come from Tennis My Life logs.

**Tech Stack:** FastAPI, Pydantic, pytest, React, Vitest, existing odds API quote store.

## Global Constraints

- Keep `/tennis/prop_picks` and the existing book chips.
- Default book is DraftKings. A missing `book` query param means DraftKings.
- Markets on the board: `moneyline`, `games_spread`, `total_games`, `games_won`.
- One moneyline row per player, side `win`, line column `ML`.
- One games-spread row per player, side `cover`, line is that player's handicap.
- Total games and games won keep over/under rows.
- PrizePicks `Total Games` and Underdog `games_played` map to `total_games`.
- PrizePicks `Total Games Won` maps to `games_won`.
- Set spread, total sets, sets won, aces, double faults, break points, tie breaks, and fantasy score stay off the board.
- Hit rates use Tennis My Life match logs. A push is not a hit.
- Tennis ingest is enabled so the board can read game and prop quotes from the odds API.
- DraftKings, FanDuel, PrizePicks, and Underdog tennis scrapers publish game lines after each scrape.
- Snapshot files still write when ingest fails.
- A book with no tennis quotes contributes no chips.
- The board reads the odds API. It does not read parquet files.
- Tests first. Do not commit unless the user asks.

## File map

- Modify: `src/odds/ingest.py` — allow `tennis`.
- Modify: `src/odds/normalize/mappers.py` — split `A vs B` event names.
- Modify: `src/scrapers/tennis/tennis_draftking.py`, `tennis_fanduel.py`, `tennis_prizepick.py`, `tennis_underdog.py` — publish game lines.
- Modify: `backend/app/core/odds_snapshots.py` — add `fetch_latest_game`.
- Modify: `backend/app/domains/tennis/prop_stat_keys.py` — board markets only.
- Modify: `backend/app/domains/tennis/match_logs.py` — win flag and opponent games.
- Modify: `backend/app/domains/tennis/prop_board_form.py` — win/cover scoring.
- Create: `backend/app/domains/tennis/schemas_prop_board.py`.
- Modify: `backend/app/domains/tennis/prop_board.py`, `routes.py`.
- Modify: tennis frontend page, hook, API helper, filters/table usage.
- Modify: matching tests listed in each task.

---

### Task 1: Allow tennis ingest

**Files:**
- Modify: `src/odds/ingest.py:178`
- Test: `src/scrapers/tests/odds/test_ingest_tennis.py`

**Interfaces:**
- Consumes: `_publish_writer(league, book, fetched_at, kinds, build)`
- Produces: tennis is an accepted ingest league; unknown leagues still skip

- [ ] **Step 1: Write the failing test**

```python
from datetime import datetime, timezone

from src.odds import ingest


def test_publish_writer_accepts_tennis(monkeypatch):
    seen: list[str] = []

    def fake_publish(league, book, quotes, **_kwargs):
        seen.append(league)
        return []

    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    monkeypatch.setattr(ingest, "publish", fake_publish)
    ingest._publish_writer(
        "tennis",
        "draftkings",
        datetime(2026, 12, 20, tzinfo=timezone.utc),
        kinds=("game",),
        build=lambda _when: [],
    )
    assert seen == ["tennis"]


def test_publish_writer_still_skips_unknown_league(monkeypatch, caplog):
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    ingest._publish_writer(
        "cricket",
        "draftkings",
        datetime(2026, 12, 20, tzinfo=timezone.utc),
        kinds=("game",),
        build=lambda _when: [],
    )
    assert "odds ingest skipped league=cricket" in caplog.text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest src/scrapers/tests/odds/test_ingest_tennis.py -v`
Expected: FAIL because tennis is skipped (`seen == []`)

- [ ] **Step 3: Write minimal implementation**

In `src/odds/ingest.py` `_publish_writer`:

```python
if league_norm not in {"mlb", "nba", "wnba", "nfl", "tennis"}:
    logger.error("odds ingest skipped league=%s book=%s", league, book)
    return
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest src/scrapers/tests/odds/test_ingest_tennis.py -v`
Expected: PASS

- [ ] **Step 5: Commit only if the user asked**

```bash
git add src/odds/ingest.py src/scrapers/tests/odds/test_ingest_tennis.py
git commit -m "feat: allow tennis odds ingest"
```

---

### Task 2: Map tennis `vs` game lines

**Files:**
- Modify: `src/odds/normalize/mappers.py:638-642`
- Test: `src/scrapers/tests/odds/test_normalize.py`

**Interfaces:**
- Consumes: DraftKings tennis rows `{market, event_name, side, line, american}`
- Produces: `team_line_rows_to_quotes(..., book="draftkings", league="tennis")` returns moneyline/spread/total quotes

Tennis event names are `A vs B`. `_split_at` currently returns `(None, None)` unless the name contains ` @ `, so `_named_or_team_side` drops every tennis moneyline and spread.

- [ ] **Step 1: Write the failing test**

Add to `src/scrapers/tests/odds/test_normalize.py`:

```python
from datetime import datetime, timezone

from src.odds.normalize.mappers import team_line_rows_to_quotes


def test_tennis_vs_event_maps_moneyline_spread_and_total():
    when = datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc)
    quotes = team_line_rows_to_quotes(
        [
            {
                "market": "moneyline",
                "event_name": "Ichino Horikawa vs Ayana Yaguchi",
                "start_time": "2026-12-21T01:00:00Z",
                "side": "Ichino Horikawa",
                "line": None,
                "american": -120,
            },
            {
                "market": "spread",
                "event_name": "Ichino Horikawa vs Ayana Yaguchi",
                "start_time": "2026-12-21T01:00:00Z",
                "side": "Ayana Yaguchi",
                "line": 1.5,
                "american": -185,
            },
            {
                "market": "total",
                "event_name": "Ichino Horikawa vs Ayana Yaguchi",
                "start_time": "2026-12-21T01:00:00Z",
                "side": "over",
                "line": 21.5,
                "american": -110,
            },
        ],
        book="draftkings",
        league="tennis",
        scraped_at=when,
    )
    by_market = {(quote.market_raw, quote.side, quote.subject_name) for quote in quotes}
    assert ("moneyline", "away", "Ichino Horikawa") in by_market
    assert ("spread", "home", "Ayana Yaguchi") in by_market
    assert ("total", "over", None) in by_market
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest src/scrapers/tests/odds/test_normalize.py::test_tennis_vs_event_maps_moneyline_spread_and_total -v`
Expected: FAIL because `quotes` is empty

- [ ] **Step 3: Write minimal implementation**

Replace `_split_at` in `src/odds/normalize/mappers.py`:

```python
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
```

First listed player is away, matching Kalshi's listed-team convention.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest src/scrapers/tests/odds/test_normalize.py::test_tennis_vs_event_maps_moneyline_spread_and_total -v`
Expected: PASS

- [ ] **Step 5: Commit only if the user asked**

```bash
git add src/odds/normalize/mappers.py src/scrapers/tests/odds/test_normalize.py
git commit -m "fix: map tennis vs event names onto game quotes"
```

---

### Task 3: Publish tennis game lines from DraftKings, FanDuel, PrizePicks, and Underdog

**Files:**
- Modify: `src/scrapers/tennis/tennis_draftking.py:337-348`
- Modify: `src/scrapers/tennis/tennis_fanduel.py:233-244`
- Modify: `src/scrapers/tennis/tennis_prizepick.py:133-146`
- Modify: `src/scrapers/tennis/tennis_underdog.py:132-145`
- Test: `src/scrapers/tests/scrapers/test_tennis_publish_game_lines.py`

**Interfaces:**
- Consumes: `publish_team_lines(league, book, game_lines, fetched_at=...)`
- Produces: each of those four tennis scrapers calls `publish_team_lines("tennis", book, game_lines, ...)` after writing snapshots

- [ ] **Step 1: Write the failing test**

```python
from pathlib import Path


def _source(name: str) -> str:
    return (Path(__file__).resolve().parents[2] / "tennis" / name).read_text()


def test_tennis_sportsbooks_publish_game_lines():
    for name, book in (
        ("tennis_draftking.py", "draftkings"),
        ("tennis_fanduel.py", "fanduel"),
        ("tennis_prizepick.py", "prizepicks"),
        ("tennis_underdog.py", "underdog"),
    ):
        source = _source(name)
        assert "publish_team_lines" in source
        assert f'"{book}"' in source or f"'{book}'" in source
        assert '"tennis"' in source or "'tennis'" in source
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest src/scrapers/tests/scrapers/test_tennis_publish_game_lines.py -v`
Expected: FAIL with `publish_team_lines` missing

- [ ] **Step 3: Write minimal implementation**

DraftKings, after `load_draftkings_snapshot(...)` succeeds or in the same `try` after the props load:

```python
from src.odds.ingest import publish_team_lines

publish_team_lines(
    "tennis",
    "draftkings",
    [line.to_dict() for line in lines],
    fetched_at=datetime.now(timezone.utc),
)
```

FanDuel, same pattern with `"fanduel"` and `lines`.

PrizePicks, after `load_prizepicks_snapshot`:

```python
from src.odds.ingest import publish_team_lines

publish_team_lines(
    "tennis",
    "prizepicks",
    [line.to_dict() for line in team_lines],
    fetched_at=datetime.now(timezone.utc),
)
```

Underdog, after `load_underdog_snapshot`:

```python
from src.odds.ingest import publish_team_lines

publish_team_lines(
    "tennis",
    "underdog",
    [line.to_dict() for line in team_lines],
    fetched_at=datetime.now(timezone.utc),
)
```

Keep these calls inside the existing ingest `try` so a publish error is logged and the snapshot stays.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest src/scrapers/tests/scrapers/test_tennis_publish_game_lines.py src/scrapers/tests/scrapers/test_tennis_books.py src/scrapers/tests/scrapers/test_tennis_prizepick.py src/scrapers/tests/scrapers/test_tennis_underdog.py -v`
Expected: PASS

- [ ] **Step 5: Commit only if the user asked**

```bash
git add src/scrapers/tennis/tennis_draftking.py src/scrapers/tennis/tennis_fanduel.py src/scrapers/tennis/tennis_prizepick.py src/scrapers/tennis/tennis_underdog.py src/scrapers/tests/scrapers/test_tennis_publish_game_lines.py
git commit -m "feat: publish tennis game lines for sportsbooks and DFS"
```

---

### Task 4: Canonical tennis board markets

**Files:**
- Modify: `backend/app/domains/tennis/prop_stat_keys.py`
- Test: `backend/tests/test_tennis_prop_stat_keys.py`

**Interfaces:**
- Consumes: book labels and game `market_raw` values
- Produces:
  - `canonical_tennis_stat_key(stat: str) -> str | None` returns only `games_won` or `total_games`
  - `canonical_tennis_game_market(market: str) -> str | None` returns `moneyline`, `games_spread`, or `total_games`

- [ ] **Step 1: Write the failing test**

Replace `backend/tests/test_tennis_prop_stat_keys.py` with:

```python
from app.domains.tennis.prop_stat_keys import (
    canonical_tennis_game_market,
    canonical_tennis_stat_key,
)


def test_board_keeps_games_won_and_total_games():
    assert canonical_tennis_stat_key("Games Won") == "games_won"
    assert canonical_tennis_stat_key("Total Games Won") == "games_won"
    assert canonical_tennis_stat_key("Total Games") == "total_games"
    assert canonical_tennis_stat_key("games_played") == "total_games"


def test_unused_player_stats_are_ignored():
    assert canonical_tennis_stat_key("Aces") is None
    assert canonical_tennis_stat_key("Double Faults") is None
    assert canonical_tennis_stat_key("Break Points Won") is None
    assert canonical_tennis_stat_key("Tie Breaks") is None
    assert canonical_tennis_stat_key("Sets Won") is None
    assert canonical_tennis_stat_key("Fantasy Score") is None
    assert canonical_tennis_stat_key("1st Set Games Won") is None


def test_game_markets_map_to_board_keys():
    assert canonical_tennis_game_market("moneyline") == "moneyline"
    assert canonical_tennis_game_market("spread") == "games_spread"
    assert canonical_tennis_game_market("total") == "total_games"
    assert canonical_tennis_game_market("set_spread") is None
    assert canonical_tennis_game_market("total_sets") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_prop_stat_keys.py -v`
Expected: FAIL because aces still maps and `canonical_tennis_game_market` is missing

- [ ] **Step 3: Write minimal implementation**

```python
"""Canonical tennis board markets: moneyline, games spread, total games, games won."""

from __future__ import annotations

import re

_PROP_CANONICAL = frozenset({"games_won", "total_games"})
_PROP_ALIASES = {
    "player_total_games_won": "games_won",
    "player_games_won": "games_won",
    "total_games_won": "games_won",
    "games_played": "total_games",
    "total_games_played": "total_games",
}
_GAME_MARKETS = {
    "moneyline": "moneyline",
    "spread": "games_spread",
    "games_spread": "games_spread",
    "total": "total_games",
    "total_games": "total_games",
}
_NON_WORD = re.compile(r"[^a-z0-9]+")
_PERIOD = re.compile(
    r"(?:^|_)(?:[1-5](?:st|nd|rd|th)_set|set_[1-5]|first_set|second_set|third_set|fourth_set|fifth_set|listed_set)(?:_|$)"
)


def _norm(stat: str) -> str:
    text = stat.strip().lower().replace("&", " and ").replace("+", " ")
    return _NON_WORD.sub("_", text).strip("_")


def canonical_tennis_stat_key(stat: str) -> str | None:
    key = _norm(stat)
    if not key or _PERIOD.search(key):
        return None
    if key in _PROP_CANONICAL:
        return key
    return _PROP_ALIASES.get(key)


def canonical_tennis_game_market(market: str) -> str | None:
    return _GAME_MARKETS.get(_norm(market))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_prop_stat_keys.py -v`
Expected: PASS

- [ ] **Step 5: Commit only if the user asked**

```bash
git add backend/app/domains/tennis/prop_stat_keys.py backend/tests/test_tennis_prop_stat_keys.py
git commit -m "feat: limit tennis board keys to match and game markets"
```

---

### Task 5: Match-log win flag and opponent games

**Files:**
- Modify: `backend/app/domains/tennis/match_logs.py:73-76`
- Test: `backend/tests/test_tennis_match_logs.py`

**Interfaces:**
- Consumes: existing `games_from_row`
- Produces: each player-match has `stats["won"]` (`1` or `0`) and `stats["opponent_games"]`

- [ ] **Step 1: Write the failing test**

Add to `backend/tests/test_tennis_match_logs.py`:

```python
def test_games_from_row_records_win_and_opponent_games():
    games = games_from_row(
        {
            "tourney_date": "20260102",
            "match_num": "1",
            "winner_name": "Sebastian Baez",
            "loser_name": "Jaume Munar",
            "score": "6-4 6-4",
        }
    )
    by_name = {game["player"]: game for game in games}
    assert by_name["Sebastian Baez"]["stats"]["won"] == 1
    assert by_name["Sebastian Baez"]["stats"]["opponent_games"] == 8
    assert by_name["Jaume Munar"]["stats"]["won"] == 0
    assert by_name["Jaume Munar"]["stats"]["opponent_games"] == 12
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_match_logs.py::test_games_from_row_records_win_and_opponent_games -v`
Expected: FAIL with `KeyError: 'won'`

- [ ] **Step 3: Write minimal implementation**

In `games_from_row`, after stats are built:

```python
winner_stats["won"] = 1
loser_stats["won"] = 0
if parsed is not None:
    winner_games, loser_games, *_rest = parsed
    winner_stats["opponent_games"] = loser_games
    loser_stats["opponent_games"] = winner_games
```

Keep the existing games_won / games_played assignment.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_match_logs.py -v`
Expected: PASS

- [ ] **Step 5: Commit only if the user asked**

```bash
git add backend/app/domains/tennis/match_logs.py backend/tests/test_tennis_match_logs.py
git commit -m "feat: record tennis match wins and opponent games"
```

---

### Task 6: Hit rates for win, cover, totals, and games won

**Files:**
- Modify: `backend/app/domains/tennis/prop_board_form.py`
- Test: `backend/tests/test_tennis_prop_board_form.py`

**Interfaces:**
- Consumes: match-log games with `won`, `games_won`, `opponent_games`, `games_played`
- Produces: `hit_rates(stat, side, line, games)` scores `moneyline`/`win`, `games_spread`/`cover`, `total_games`, `games_won`

- [ ] **Step 1: Write the failing test**

Add to `backend/tests/test_tennis_prop_board_form.py`:

```python
def test_moneyline_and_spread_hit_rates(tmp_path: Path):
    _write(
        tmp_path,
        "2026.csv",
        _HEADER
        + "20260101,1,Iga Swiatek,Ann Li,6-0 6-0,1,0,0,0,0,0,0,1\n"
        + "20260201,1,Ann Li,Iga Swiatek,6-4 6-4,1,0,0,0,0,0,0,1\n"
        + "20260301,1,Iga Swiatek,Ann Li,7-6 6-4,1,0,0,0,0,0,0,1\n",
    )
    context = load_hit_context(season=2026, directory=tmp_path)
    games = context.current["iga swiatek"]

    assert hit_rates("moneyline", "win", 0.0, games)[0] == 67
    assert hit_rates("games_spread", "cover", -3.5, games)[0] == 33
    assert hit_rates("games_spread", "cover", -3.0, games)[0] == 33
    assert hit_rates("total_games", "over", 20.5, games)[0] == 33
    assert hit_rates("games_won", "over", 12.5, games)[0] == 33
```

Score notes for Swiatek:
- 6-0 6-0: win, margin +12, covers -3.5, total games 12, games won 12
- lost 6-4 6-4: loss, margin -4, does not cover -3.5, total 20, games won 8
- 7-6 6-4: win, margin +3, does not cover -3.5, push on -3.0 is not a hit, total 23, games won 13

L5 window uses all 3 matches, so 2/3 → 67 and 1/3 → 33.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_prop_board_form.py::test_moneyline_and_spread_hit_rates -v`
Expected: FAIL because `_actual("moneyline")` is missing and sides `win`/`cover` are unhandled

- [ ] **Step 3: Write minimal implementation**

Update `_actual` and `_hit_count`:

```python
def _actual(stat: str, game: dict[str, Any]) -> float | None:
    stats = game.get("stats") or {}
    if stat == "moneyline":
        value = stats.get("won")
    elif stat == "games_spread":
        won = stats.get("games_won")
        opp = stats.get("opponent_games")
        if won is None or opp is None:
            return None
        return float(won) - float(opp)
    elif stat == "total_games":
        value = stats.get("games_played")
    else:
        value = stats.get(stat)
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _hit_count(stat: str, side: str, line: float, window: list[dict[str, Any]]) -> dict[str, int] | None:
    if not window:
        return None
    hits = 0
    for game in window:
        actual = _actual(stat, game)
        if actual is None:
            return None
        if side == "win" and actual > 0:
            hits += 1
        elif side == "cover" and actual + line > 0:
            hits += 1
        elif side == "over" and actual > line:
            hits += 1
        elif side == "under" and actual < line:
            hits += 1
    return {"hits": hits, "n": len(window)}
```

Keep `_with_stat` skipping matches with no actual value.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_prop_board_form.py tests/test_tennis_match_logs.py -v`
Expected: PASS. Update the existing aces hit-rate tests in the same file to use `games_won` so they still cover windows, pushes, and missing stats.

- [ ] **Step 5: Commit only if the user asked**

```bash
git add backend/app/domains/tennis/prop_board_form.py backend/tests/test_tennis_prop_board_form.py
git commit -m "feat: score tennis moneyline and games spread hit rates"
```

---

### Task 7: Tennis board schema, game-quote fetch, and board assembly

**Files:**
- Create: `backend/app/domains/tennis/schemas_prop_board.py`
- Modify: `backend/app/core/odds_snapshots.py`
- Modify: `backend/app/domains/tennis/prop_board.py`
- Modify: `backend/app/domains/tennis/routes.py`
- Test: `backend/tests/test_tennis_prop_board.py`
- Test: `backend/tests/test_tennis_props_route.py`

**Interfaces:**
- Consumes: `fetch_latest_game(book, "tennis")`, prop fetchers, `canonical_tennis_game_market`, `canonical_tennis_stat_key`, hit-rate helpers
- Produces:
  - `fetch_latest_game(book: str, league: str = "tennis") -> list[dict]`
  - `resolve_board_book(None) == "draftkings"`
  - `get_tennis_prop_board(book) -> TennisPropBoardResponse`
  - rows with sides `win|cover|over|under` and `line: float | None`

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_tennis_prop_board.py` — replace aces fixtures with:

```python
from app.domains.tennis.prop_board import collect_board_quotes, get_tennis_prop_board, resolve_board_book
from app.domains.tennis.schemas_prop_board import TennisBoardQuote


def test_default_book_is_draftkings():
    assert resolve_board_book(None) == "draftkings"


@pytest.mark.asyncio
async def test_board_builds_moneyline_spread_and_total_rows(monkeypatch):
    quotes = [
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "moneyline", None, "draftkings", "win", -150, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "games_spread", -3.5, "draftkings", "cover", -110, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "total_games", 22.5, "draftkings", "over", -110, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "total_games", 22.5, "draftkings", "under", -110, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "games_won", 12.5, "prizepicks", "over", None, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "games_won", 12.5, "prizepicks", "under", None, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "aces", 6.5, "draftkings", "over", -110, "vs", "2099-01-01T18:00:00Z"),
    ]
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.collect_board_quotes",
        lambda: (quotes, {"iga swiatek": datetime(2099, 1, 1, 18, tzinfo=timezone.utc)}, {"iga swiatek": "Opponent"}),
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.load_hit_context",
        lambda: HitContext({}, {}, True),
    )

    board = await get_tennis_prop_board("draftkings")
    stats = {(row.stat, row.side, row.line) for row in board.rows}
    assert ("moneyline", "win", None) in stats
    assert ("games_spread", "cover", -3.5) in stats
    assert ("total_games", "over", 22.5) in stats
    assert ("games_won", "over", 12.5) not in stats
    assert all(row.stat != "aces" for row in board.rows)
    ml = next(row for row in board.rows if row.stat == "moneyline")
    assert ml.market_label == "Moneyline"
    assert ml.anchor.american == -150
```

Also rewrite `test_collect_board_quotes_loads_every_scraped_tennis_book` so game fetchers are stubbed:

```python
def test_collect_board_quotes_loads_game_and_games_won_quotes(monkeypatch):
    calls = []

    def game_rows(book):
        def fetch(book_name, league="tennis"):
            calls.append((book_name, league, "game"))
            return [{
                "team": "Iga Swiatek",
                "home_team": "Opponent",
                "away_team": "Iga Swiatek",
                "market_type": "moneyline",
                "side": "away",
                "points": None,
                "american_price": -150,
                "start_time": "2099-01-01T18:00:00Z",
            }]
        return fetch

    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_game", game_rows("draftkings"))
    for name in (
        "fetch_latest_prizepicks",
        "fetch_latest_underdog",
        "fetch_latest_pinnacle",
        "fetch_latest_draftkings",
        "fetch_latest_fanduel",
        "fetch_latest_kalshi",
        "fetch_latest_prophetx",
        "fetch_latest_novig",
    ):
        monkeypatch.setattr(f"app.domains.tennis.prop_board.{name}", lambda league="tennis", **_k: [])

    quotes, starts, opponents = collect_board_quotes()
    assert quotes[0].stat == "moneyline"
    assert quotes[0].side == "win"
    assert quotes[0].player_name == "Iga Swiatek"
    assert opponents["iga swiatek"] == "Opponent"
```

Route test: default GET uses DraftKings. Update the sample response type to `TennisPropBoardResponse`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_prop_board.py tests/test_tennis_props_route.py -v`
Expected: FAIL on missing schema, default book, and aces rows

- [ ] **Step 3: Write minimal implementation**

`backend/app/core/odds_snapshots.py`:

```python
def fetch_latest_game(book: str, league: str = "tennis") -> list[dict]:
    """Return full-game quotes for one book. Tennis moneylines live here."""
    from app.core.odds_api import legacy_rows

    return legacy_rows(
        _normalized_league(league, "tennis"),
        book=book,
        kind="game",
        shape="exchange_team",
    )
```

`backend/app/domains/tennis/schemas_prop_board.py`: copy NBA chip/hit/game-value models, then:

```python
Side = Literal["win", "cover", "over", "under"]

class TennisPropBoardRow(BaseModel):
    model_config = _RESPONSE_CONFIG
    player_key: str | None = None
    player_name: str
    headshot_url: str | None = None
    opponent_abbrev: str | None = None
    stat: str
    market_label: str
    side: Side
    line: float | None = None
    game_start_at: datetime | None = None
    anchor: TennisPropBoardBookChip
    books: list[TennisPropBoardBookChip] = Field(default_factory=list)
    ip_pct: int | None = None
    hit_l5: int | None = None
    hit_l10: int | None = None
    hit_l15: int | None = None
    hit_h2h: int | None = None
    hits_l10: HitCount | None = None
    hits_h2h: HitCount | None = None
    last10: list[GameValue] = Field(default_factory=list)

class TennisPropBoardResponse(BaseModel):
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)
    rows: list[TennisPropBoardRow] = Field(default_factory=list)
```

Reuse NBA chip field names (`book`, `american`, `url`, `line`, `over_american`, `under_american`, `devig_pct`) so the existing odds chips keep working. For moneyline/spread, put the posted price in `american` and leave over/under null.

`TennisBoardQuote` fields: `player_name`, `player_key`, `stat`, `line`, `book`, `side`, `american`, `opponent`, `start_time`.

`collect_board_quotes`:
- For each book in `BOOK_CHIP_ORDER`, call `fetch_latest_game(book, "tennis")`.
- Moneyline/spread: player is `team` or the home/away name matching `side`; opponent is the other player; side becomes `win` or `cover`.
- Total: emit over and under rows for **both** `away_team` and `home_team`.
- Drop set markets via `canonical_tennis_game_market`.
- Also load prop fetchers, keep only `games_won` and PrizePicks/Underdog `total_games`.
- PrizePicks American stays `-137` when price is missing.

`resolve_board_book`:

```python
def resolve_board_book(book: str | None) -> str:
    if book is None:
        return "draftkings"
    if book not in BOOK_CHIP_ORDER:
        raise UnknownBoardBookError(book)
    return book
```

`get_tennis_prop_board` clusters on `(player_key, stat, line, side)` because moneyline has no over/under pair. Skip clusters with no quote from the anchor book. Keep the existing `prop_still_upcoming` filter so started matches drop off. Labels:

```python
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
```

Route response model becomes `TennisPropBoardResponse`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && PYTHONPATH=..:. pytest tests/test_tennis_prop_board.py tests/test_tennis_props_route.py tests/test_tennis_prop_stat_keys.py tests/test_tennis_prop_board_form.py -v`
Expected: PASS

- [ ] **Step 5: Commit only if the user asked**

```bash
git add backend/app/domains/tennis backend/app/core/odds_snapshots.py backend/tests/test_tennis_prop_board.py backend/tests/test_tennis_props_route.py
git commit -m "feat: build tennis props board from match and game odds"
```

---

### Task 8: Tennis props page defaults and row display

**Files:**
- Modify: `frontend/src/pages/TennisPropPicksPage.tsx`
- Modify: `frontend/src/features/tennis/hooks/useTennisPropBoard.ts`
- Modify: `frontend/src/shared/lib/api.ts`
- Modify: `frontend/src/features/nba/league/NbaPropPicksFilters.tsx`
- Modify: `frontend/src/features/nba/league/NbaPropPicksTable.tsx`
- Modify: `frontend/src/features/nba/league/filterNbaPropBoard.ts`
- Test: `frontend/src/features/tennis/hooks/useTennisPropBoard.test.tsx`
- Test: `frontend/src/app/AppRouter.test.tsx`
- Test: `frontend/src/features/home/lib/prefetchPropsBoard.test.ts`

**Interfaces:**
- Consumes: tennis board JSON with sides `win|cover|over|under` and nullable `line`
- Produces: default fetch `book=draftkings`; line cell `ML` / handicap / total; side filter Win/Cover/Over/Under

- [ ] **Step 1: Write the failing tests**

In `useTennisPropBoard.test.tsx`, expect `"draftkings"` instead of `"prizepicks"`.

In `AppRouter.test.tsx`:

```tsx
expect(fetchMock).toHaveBeenCalledWith(
  "/api/tennis/props/board?book=draftkings",
  expect.objectContaining({ cache: "no-store" }),
);
```

and the player-URL redirect test should also expect `book=draftkings`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/features/tennis/hooks/useTennisPropBoard.test.tsx src/app/AppRouter.test.tsx`
Expected: FAIL, still seeing `prizepicks`

- [ ] **Step 3: Write minimal implementation**

- Default book string is `"draftkings"` in the tennis hook, page, prefetch, and `fetchTennisPropBoard`.
- Page clears the `book` query param when the chosen book is DraftKings.
- Widen tennis row typing in `api.ts` to a tennis response type after OpenAPI regen. Until then, add:

```ts
export type ApiTennisPropBoardRow = Omit<ApiNbaPropBoardRow, "side" | "line"> & {
  side: "win" | "cover" | "over" | "under";
  line: number | null;
};
```

- `NbaPropPicksFilters` accepts optional `sideOptions` and `defaultBook`. Tennis passes:

```ts
sideOptions={[
  { value: "win", label: "Win" },
  { value: "cover", label: "Cover" },
  { value: "over", label: "Over" },
  { value: "under", label: "Under" },
]}
defaultBook="draftkings"
```

- `NbaPropPicksTable` line cell: if `row.line == null`, show `ML`; otherwise show the number. Form bars: treat `win` like over vs `0.5` using last10 values `1/0`; treat `cover` as over vs `0` using stored margin if last10 values are margins. Backend `last10.value` for moneyline is `1` or `0`; for spread it is game margin.

- [ ] **Step 4: Export OpenAPI and regenerate types**

Run:

```bash
python scripts/export_openapi.py
cd frontend && npm run generate:api
```

Expected: `frontend/openapi.json` and `api.schema.d.ts` include tennis `win`/`cover` and nullable `line`.

- [ ] **Step 5: Run frontend tests**

Run: `cd frontend && npm test -- src/features/tennis src/app/AppRouter.test.tsx src/features/home/lib/prefetchPropsBoard.test.ts`
Expected: PASS

- [ ] **Step 6: Commit only if the user asked**

```bash
git add frontend/src/pages/TennisPropPicksPage.tsx frontend/src/features/tennis frontend/src/shared/lib/api.ts frontend/src/shared/lib/api.schema.d.ts frontend/openapi.json frontend/src/features/nba/league/NbaPropPicksFilters.tsx frontend/src/features/nba/league/NbaPropPicksTable.tsx frontend/src/app/AppRouter.test.tsx
git commit -m "feat: default tennis props to DraftKings match odds"
```

---

### Task 9: Verify the live tennis props page

**Files:**
- None, unless verification finds a bug

- [ ] **Step 1: Re-scrape tennis with ingest on**

Run from repo root, with the odds API and backend already using the local env:

```bash
ODDS_INGEST_ENABLED=1 python -m src.scrapers.run_all_odds --league tennis
```

Expected: DraftKings team snapshot still writes; ingest no longer logs `odds ingest skipped league=tennis`.

- [ ] **Step 2: Hit the board API**

Run: `curl -s "http://127.0.0.1:8001/api/tennis/props/board?book=draftkings"`
Expected: JSON rows whose `stat` values are only `moneyline`, `games_spread`, `total_games`, or `games_won`. At least one `moneyline` row if DraftKings has a current slate.

- [ ] **Step 3: Browser check**

Open `http://127.0.0.1:5173/tennis/prop_picks`. Confirm:
- DraftKings is the default book
- Moneyline rows show `ML` and a Win side
- Games spread / total games appear when those quotes exist
- Aces and fantasy score are absent
- Switching books still loads
- Started matches stay hidden

- [ ] **Step 4: Run the focused suites**

```bash
python -m pytest src/scrapers/tests/odds/test_ingest_tennis.py src/scrapers/tests/odds/test_normalize.py src/scrapers/tests/scrapers/test_tennis_publish_game_lines.py -v
cd backend && PYTHONPATH=..:. pytest tests/test_tennis_prop_stat_keys.py tests/test_tennis_match_logs.py tests/test_tennis_prop_board_form.py tests/test_tennis_prop_board.py tests/test_tennis_props_route.py -v
cd frontend && npm test -- src/features/tennis src/app/AppRouter.test.tsx
```

Expected: PASS

---

## Spec coverage

- Markets and row model: Tasks 4, 7, 8
- Default DraftKings: Tasks 7, 8
- Tennis ingest: Task 1
- `vs` mapping so published lines become quotes: Task 2
- DK/FD/PP/UD game-line publish: Task 3
- Hit rates and push rule: Tasks 5, 6
- UI filters and `ML` line: Task 8
- Empty books / 422 / snapshot-on-ingest-failure: Tasks 3, 7
- Browser verification: Task 9
- Out of scope items are not tasked
