# Simulation Pregame Grade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show the last pre-tip My model prediction on finished simulation games and grade it against the actual score and the closing spread and total.

**Architecture:** Precompute stops at tip and keeps the last saved run only when `finished_at` is before tip. A small closing-line helper reads NBA game closing quotes with the existing DraftKings, FanDuel, Pinnacle order. The listed-game payload and the ready payload carry the actual score and close so the slate cards and the opened game can render the grade.

**Tech Stack:** FastAPI, pytest, React, Vitest, Testing Library.

## Global Constraints

- The graded run is the last saved My model run that finished before tip.
- That run uses the latest RotoWire starters and the RotoWire outs from the main roster at the time of the run.
- At tip, that saved run freezes. After tip the model does not rerun, even if RotoWire later changes a starter or an out.
- A run that finishes after tip does not count. If no run finished before tip, the page says the pregame prediction was not saved.
- Tonight's already-saved December 26 runs finished after those games were final. They are not graded.
- Finished slate cards show the model score and the actual score.
- Opening a finished game shows model score versus actual score, model spread versus closing spread using the run's average home margin, and model total versus closing total using the run's average total.
- Upcoming and live games keep the current prediction view. Live games do not show a final grade.
- The close is the last main spread and total before tip.
- Book order is DraftKings, then FanDuel, then Pinnacle, then any other book already on the board.
- If a close is missing, that line stays blank. The page does not invent a spread or total.
- The current live or postgame market line is not used as the close.
- Do not grade player box scores, add a separate results page, or change the engine, minutes, or calibration.
- Tests first. Do not commit unless the user asks.
- Backend tests run from `backend/` with `PYTHONPATH=..:. .venv/bin/python -m pytest`.
- Frontend tests run from `frontend/` with `NODE_OPTIONS=--no-experimental-webstorage npm test -- src/pages/SimulationsPage.test.tsx`.

## File map

- Modify: `backend/app/domains/nba/simulation/precompute.py` — freeze runs at tip; put scores and close on listed final games.
- Modify: `backend/app/domains/nba/simulation/store.py` — `pregame_result(event_id, tip)` keeps a run only when it finished before tip.
- Create: `backend/app/domains/nba/simulation/closing.py` — closing spread and total for one game.
- Modify: `backend/app/domains/nba/simulation/schemas.py` — listed-game and ready grade fields.
- Modify: `backend/app/domains/nba/routes.py` — ready returns only a pre-tip run and attaches actual score and close for a final game.
- Modify: `backend/tests/test_nba_simulation_visitor.py` — freeze, post-tip reject, listed grade fields.
- Create: `backend/tests/test_nba_simulation_closing.py` — book order and missing close.
- Modify: `frontend/src/shared/lib/api.ts` — listed-game and run grade fields.
- Modify: `frontend/src/pages/SimulationsPage.tsx` — card scores and finished-game grade.
- Modify: `frontend/src/pages/SimulationsPage.test.tsx` — card and grade copy.
- Modify: `backend/app/domains/nba/simulation/README.md` — freeze and grade rules.

---

### Task 1: Freeze the last pre-tip run

**Files:**
- Modify: `backend/app/domains/nba/simulation/store.py`
- Modify: `backend/app/domains/nba/simulation/precompute.py`
- Modify: `backend/app/domains/nba/routes.py`
- Test: `backend/tests/test_nba_simulation_visitor.py`

**Interfaces:**
- Consumes: `saved_result(event_id) -> dict | None` with `finished_at` and `summary`
- Produces: `pregame_result(event_id: str, tip: str | None) -> dict | None`

- [ ] **Step 1: Write the failing tests**

Add to `backend/tests/test_nba_simulation_visitor.py`:

```python
@pytest.mark.asyncio
async def test_lineup_change_after_tip_does_not_rerun(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    assert engine.calls == 1
    changed = _lineup(away_out=["Away 5"])
    _patch_loop(
        monkeypatch,
        engine,
        changed,
        board_games=[_game(status="live")],
    )
    await precompute_today()
    assert engine.calls == 1
    assert saved_result(EVENT) is not None


@pytest.mark.asyncio
async def test_run_that_finishes_after_tip_is_not_the_pregame_prediction(store, monkeypatch) -> None:
    from app.domains.nba.simulation.store import pregame_result, save_result

    engine = RecordingEngine()
    setup = GameSetup(
        event_id=EVENT,
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=_players(),
        score_mode="model",
    )
    result = engine.simulate(setup, 2, 1)
    save_result(
        EVENT,
        signature={"away": {"starters": [], "out": []}, "home": {"starters": [], "out": []}},
        slate_date="2026-12-26",
        setup=setup,
        engine=engine,
        result=result,
        summary={
            "run_id": "late-1",
            "runs": 2,
            "as_of": "2026-12-27T06:30:00Z",
            "engine": {"mode": "nba_v1", "is_placeholder": False},
            "setup": {"event_id": EVENT, "minutes": {}, "score": None},
            "away_score": 50,
            "home_score": 50,
            "away_win_pct": 0.5,
            "home_win_pct": 0.5,
            "home_margin": 0,
            "total": 100,
            "margin_hist": [],
            "total_hist": [],
            "box_score": [],
        },
        payload={"away": {"players": []}, "home": {"players": []}},
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.store.datetime",
        type("D", (), {"now": staticmethod(lambda tz=None: datetime(2026, 12, 27, 1, 30, tzinfo=ET)), "fromisoformat": datetime.fromisoformat}),
    )
    assert pregame_result(EVENT, "2026-12-26T19:00:00") is None
```

Also change `test_yesterday_slate_stays_after_midnight_until_rotowire_flips` so a live game with no pre-tip run stays listed and `engine.calls == 0`.

Change `test_listed_game_stays_from_live_through_final` so the first scheduled run still happens, then live/final keep that same run and `engine.calls` stays 1.

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=..:. .venv/bin/python -m pytest tests/test_nba_simulation_visitor.py::test_lineup_change_after_tip_does_not_rerun tests/test_nba_simulation_visitor.py::test_run_that_finishes_after_tip_is_not_the_pregame_prediction tests/test_nba_simulation_visitor.py::test_yesterday_slate_stays_after_midnight_until_rotowire_flips -q --tb=short`

Expected: FAIL because `pregame_result` is missing and a live game with no saved run still starts a catch-up run.

- [ ] **Step 3: Write the minimal implementation**

In `store.py`:

```python
def _parse_tip(tip: str | None) -> datetime | None:
    if not tip:
        return None
    text = str(tip).strip().replace("Z", "+00:00")
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ET)
    return stamp


def pregame_result(event_id: str, tip: str | None) -> dict[str, Any] | None:
    saved = saved_result(event_id)
    if saved is None:
        return None
    finished = _parse_tip(str(saved.get("finished_at") or ""))
    start = _parse_tip(tip)
    if finished is None or start is None or finished >= start:
        return None
    return saved
```

In `precompute.py`, skip every non-scheduled game before starting a run:

```python
        if game.status != "scheduled":
            continue
```

Remove the catch-up branch that reruns a started game with no saved result.

In `nba_simulation_ready`, replace `saved_result` with `pregame_result(espn_event_id, tip)`. Read tip from the listed game card or from `saved.get("payload", {}).get("start_time_et")`. If the saved run finished after tip, return `None`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=..:. .venv/bin/python -m pytest tests/test_nba_simulation_visitor.py tests/test_nba_simulation_routes.py -q --tb=short`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

```bash
git add backend/app/domains/nba/simulation/store.py backend/app/domains/nba/simulation/precompute.py backend/app/domains/nba/routes.py backend/tests/test_nba_simulation_visitor.py
git commit -m "Freeze the last NBA simulation run at tip."
```

---

### Task 2: Read the closing spread and total

**Files:**
- Create: `backend/app/domains/nba/simulation/closing.py`
- Test: `backend/tests/test_nba_simulation_closing.py`

**Interfaces:**
- Consumes: `get_closing_quotes("nba", date, kind="game")` and `build_nba_odds_lines`
- Produces: `closing_market(date: str, away: str, home: str) -> dict[str, float | None]` with keys `margin` and `total`

- [ ] **Step 1: Write the failing test**

```python
from app.domains.nba.simulation.closing import closing_market


def test_closing_market_prefers_draftkings_then_fanduel_then_pinnacle(monkeypatch) -> None:
    rows = [
        {
            "book": "pinnacle",
            "market_raw": "spread",
            "side": "home",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "Boston Celtics",
            "closing": {"line": -3.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "pinnacle",
            "market_raw": "spread",
            "side": "away",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "New York Knicks",
            "closing": {"line": 3.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "pinnacle",
            "market_raw": "total",
            "side": "over",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 220.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "pinnacle",
            "market_raw": "total",
            "side": "under",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 220.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "spread",
            "side": "home",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "Boston Celtics",
            "closing": {"line": -4.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "spread",
            "side": "away",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "New York Knicks",
            "closing": {"line": 4.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "total",
            "side": "over",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 221.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "total",
            "side": "under",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 221.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
    ]
    monkeypatch.setattr(
        "app.domains.nba.simulation.closing.get_closing_quotes",
        lambda *args, **kwargs: rows,
    )
    packed = closing_market("2026-12-26", "NYK", "BOS")
    assert packed == {"margin": 4.5, "total": 221.5}


def test_missing_close_stays_blank(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.domains.nba.simulation.closing.get_closing_quotes",
        lambda *args, **kwargs: [],
    )
    assert closing_market("2026-12-26", "NYK", "BOS") == {"margin": None, "total": None}
```

Home margin uses the same sign as the current page: `margin = -home_spread`. DraftKings home spread `-4.5` becomes margin `4.5`.

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=..:. .venv/bin/python -m pytest tests/test_nba_simulation_closing.py -q --tb=short`

Expected: FAIL with `ModuleNotFoundError` or `closing_market` missing.

- [ ] **Step 3: Write minimal implementation**

```python
"""Closing spread and total for one NBA game."""

from __future__ import annotations

from app.core.odds_api import get_closing_quotes
from app.domains.nba.odds_lines import build_nba_odds_lines

_BOOKS = ("draftkings", "fanduel", "pinnacle")


def closing_market(date: str, away: str, home: str) -> dict[str, float | None]:
    raw = get_closing_quotes("nba", date, kind="game")
    lines = build_nba_odds_lines(raw, away=away, home=home)
    by_book = {book.sportsbook.strip().lower(): book for book in lines.books}
    preferred = [*_BOOKS, *by_book.keys()]
    partial = {"margin": None, "total": None}
    for name in preferred:
        book = by_book.get(name)
        latest = None if book is None else book.latest
        if latest is None:
            continue
        home_spread = None if latest.home.spread is None else latest.home.spread.line
        total = None if latest.total is None else latest.total.line
        packed = {
            "margin": None if home_spread is None else -float(home_spread),
            "total": None if total is None else float(total),
        }
        if packed["margin"] is not None and packed["total"] is not None:
            return packed
        if partial["margin"] is None and packed["margin"] is not None:
            partial["margin"] = packed["margin"]
        if partial["total"] is None and packed["total"] is not None:
            partial["total"] = packed["total"]
    return partial
```

Use `kind="game"` and do not pass `upcoming=True`. A finished game needs the close, not the upcoming board.

If `build_nba_odds_lines` cannot parse the test rows because team names are full names, keep the test rows and make `closing_market` match `away_team` / `home_team` through the same `nba_abbrev` helper `odds_lines.py` already uses.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=..:. .venv/bin/python -m pytest tests/test_nba_simulation_closing.py -q --tb=short`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

```bash
git add backend/app/domains/nba/simulation/closing.py backend/tests/test_nba_simulation_closing.py
git commit -m "Read NBA closing spread and total for simulation grades."
```

---

### Task 3: Put the grade on listed games and ready results

**Files:**
- Modify: `backend/app/domains/nba/simulation/schemas.py`
- Modify: `backend/app/domains/nba/simulation/precompute.py`
- Modify: `backend/app/domains/nba/routes.py`
- Test: `backend/tests/test_nba_simulation_visitor.py`

**Interfaces:**
- Consumes: `pregame_result(event_id, tip)`, `closing_market(date, away, home)`, scoreboard `game.away.score` and `game.home.score`
- Produces: listed-game fields `away_score`, `home_score`, `model_away_score`, `model_home_score`, `close_margin`, `close_total`, `pregame_saved`; ready fields `actual_away_score`, `actual_home_score`, `close_margin`, `close_total`

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.asyncio
async def test_final_listed_game_carries_model_and_actual_scores(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    saved = saved_result(EVENT)
    saved["finished_at"] = "2026-12-26T18:00:00-05:00"
    game = _game(status="final")
    game.away.score = 113
    game.home.score = 123
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.closing_market",
        lambda date, away, home: {"margin": 5.5, "total": 222.5},
    )
    _patch_loop(monkeypatch, engine, _lineup(), board_games=[game])
    await precompute_today()
    card = listed_games()["games"][0]
    assert card["away_score"] == 113
    assert card["home_score"] == 123
    assert card["model_away_score"] == saved["summary"]["away_score"]
    assert card["model_home_score"] == saved["summary"]["home_score"]
    assert card["close_margin"] == 5.5
    assert card["close_total"] == 222.5
    assert card["pregame_saved"] is True
```

Give `_game()` `away.score` and `home.score` defaults of `None` so older tests keep working.

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=..:. .venv/bin/python -m pytest tests/test_nba_simulation_visitor.py::test_final_listed_game_carries_model_and_actual_scores -q --tb=short`

Expected: FAIL because listed cards have no score fields.

- [ ] **Step 3: Write minimal implementation**

Add optional fields to `SimulationListedGame`:

```python
    away_score: int | None = None
    home_score: int | None = None
    model_away_score: float | None = None
    model_home_score: float | None = None
    close_margin: float | None = None
    close_total: float | None = None
    pregame_saved: bool = False
```

Add the same optional actual-score and close fields to `SimulationRunResponse`.

In `_game_card`, when `game.status == "final"`:

```python
        saved = pregame_result(event_id, game.start_time_et)
        close = closing_market(slate_date, game.away.abbrev, game.home.abbrev)
        card.update(
            {
                "away_score": game.away.score,
                "home_score": game.home.score,
                "model_away_score": None if saved is None else saved["summary"]["away_score"],
                "model_home_score": None if saved is None else saved["summary"]["home_score"],
                "close_margin": close["margin"],
                "close_total": close["total"],
                "pregame_saved": saved is not None,
            }
        )
```

In `nba_simulation_ready`, if the listed game is final, attach `actual_away_score`, `actual_home_score`, `close_margin`, and `close_total`. If `pregame_result` is `None`, return `None`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=..:. .venv/bin/python -m pytest tests/test_nba_simulation_visitor.py tests/test_nba_simulation_routes.py tests/test_nba_simulation_closing.py -q --tb=short`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

```bash
git add backend/app/domains/nba/simulation/schemas.py backend/app/domains/nba/simulation/precompute.py backend/app/domains/nba/routes.py backend/tests/test_nba_simulation_visitor.py
git commit -m "Attach pregame scores and closing lines to finished simulation games."
```

---

### Task 4: Show the grade on the simulations page

**Files:**
- Modify: `frontend/src/shared/lib/api.ts`
- Modify: `frontend/src/pages/SimulationsPage.tsx`
- Modify: `frontend/src/pages/SimulationsPage.test.tsx`

**Interfaces:**
- Consumes: listed-game fields from Task 3 and ready fields `actual_away_score`, `actual_home_score`, `close_margin`, `close_total`
- Produces: finished card copy `Model 110-109 · Final 113-123` and game-page lines for actual score, closing spread, and closing total

- [ ] **Step 1: Write the failing tests**

In `listedFrom`, pass through the new optional fields.

Add:

```tsx
  it("shows model and actual scores on a finished card", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom([
          {
            ...scoreboard.games[0],
            status: "final",
            away_score: 113,
            home_score: 123,
            model_away_score: 109.6,
            model_home_score: 108.8,
            pregame_saved: true,
          },
        ]);
      }
      return defaultHandler(url);
    });
    renderPage();
    const card = await screen.findByRole("button", { name: /New York Knicks/ });
    expect(card).toHaveTextContent("Model 110-109");
    expect(card).toHaveTextContent("Final 113-123");
  });

  it("says the pregame prediction was not saved", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom([
          { ...scoreboard.games[0], status: "final", pregame_saved: false },
        ]);
      }
      if (url.includes("/ready")) return null;
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByText("The pregame prediction was not saved."),
    ).toBeInTheDocument();
  });

  it("grades a finished game against the close", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom([
          {
            ...scoreboard.games[0],
            status: "final",
            away_score: 113,
            home_score: 123,
            model_away_score: 109.6,
            model_home_score: 108.8,
            close_margin: 5.5,
            close_total: 222.5,
            pregame_saved: true,
          },
        ]);
      }
      if (url.includes("/ready")) {
        return {
          ...run,
          actual_away_score: 113,
          actual_home_score: 123,
          close_margin: 5.5,
          close_total: 222.5,
          home_margin: -0.9,
          total: 218.4,
        };
      }
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByText("Actual 113-123")).toBeInTheDocument();
    expect(screen.getByText("Close: BOS by 5.5")).toBeInTheDocument();
    expect(screen.getByText("Close total 222.5")).toBeInTheDocument();
  });

  it("leaves a missing close blank", async () => {
    mockFetch((url) => {
      if (url.includes("/ready")) {
        return {
          ...run,
          actual_away_score: 113,
          actual_home_score: 123,
          close_margin: null,
          close_total: null,
        };
      }
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom([{ ...scoreboard.games[0], status: "final", pregame_saved: true }]);
      }
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByText("Actual 113-123")).toBeInTheDocument();
    expect(screen.queryByText(/Close:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Close total/)).not.toBeInTheDocument();
  });
```

Use the same score rounding the page already uses for projected scores. If the page currently shows one decimal, keep one decimal and change the expected card text to match that existing format.

- [ ] **Step 2: Run tests to verify they fail**

Run: `NODE_OPTIONS=--no-experimental-webstorage npm test -- src/pages/SimulationsPage.test.tsx`

Expected: FAIL because the new copy is missing.

- [ ] **Step 3: Write minimal implementation**

Extend `ApiSimulationListedGame` and `ApiSimulationRun` with the Task 3 fields.

On a final card, render:

```tsx
{game.status === "final" ? (
  game.pregameSaved ? (
    <span className="text-[14px] text-c3/70">
      Model {formatScore(game.modelAwayScore)}-{formatScore(game.modelHomeScore)}
      {" · "}
      Final {game.awayScore}-{game.homeScore}
    </span>
  ) : (
    <span className="text-[14px] text-c3/70">Pregame prediction was not saved</span>
  )
) : null}
```

Map snake_case API fields onto the card model in `loadGames`.

On the opened final game, under the projected score:

```tsx
{run.actual_away_score != null && run.actual_home_score != null ? (
  <p>Actual {run.actual_away_score}-{run.actual_home_score}</p>
) : null}
{run.close_margin != null ? (
  <p>
    Close: {run.close_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by{" "}
    {Math.abs(run.close_margin)}
  </p>
) : null}
{run.close_total != null ? <p>Close total {run.close_total}</p> : null}
```

If ready returns null for a final listed game, show `The pregame prediction was not saved.`

Live games keep the current projected-score view and do not render the actual/close grade.

- [ ] **Step 4: Run tests to verify they pass**

Run: `NODE_OPTIONS=--no-experimental-webstorage npm test -- src/pages/SimulationsPage.test.tsx`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

```bash
git add frontend/src/shared/lib/api.ts frontend/src/pages/SimulationsPage.tsx frontend/src/pages/SimulationsPage.test.tsx
git commit -m "Show pregame simulation grades on finished games."
```

---

### Task 5: Document the freeze and grade

**Files:**
- Modify: `backend/app/domains/nba/simulation/README.md`

- [ ] **Step 1: Update the visitor-page paragraph**

Replace the freeze sentence with:

```markdown
At tip, the last saved run freezes. That run used the latest RotoWire starters
and outs. After tip the model does not rerun. A finished game shows that
pre-tip score against the actual score, and the opened game also shows the
model spread and total against the closing spread and total. A run that
finished after tip is not graded. If no pre-tip run was saved, the page says
the pregame prediction was not saved.
```

- [ ] **Step 2: Re-run the focused tests**

Run: `PYTHONPATH=..:. .venv/bin/python -m pytest tests/test_nba_simulation_visitor.py tests/test_nba_simulation_routes.py tests/test_nba_simulation_closing.py -q --tb=short`

Run: `NODE_OPTIONS=--no-experimental-webstorage npm test -- src/pages/SimulationsPage.test.tsx`

Expected: PASS

- [ ] **Step 3: Commit only if the user asks**

```bash
git add backend/app/domains/nba/simulation/README.md
git commit -m "Document frozen pre-tip simulation grades."
```
