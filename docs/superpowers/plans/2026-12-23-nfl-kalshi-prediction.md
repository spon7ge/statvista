# NFL Preview Kalshi Predictions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the NFL preview ESPN matchup bar with a Kalshi Predictions chart of each team’s win chance from market open through scheduled kickoff.

**Architecture:** The backend matches a scheduled ESPN NFL game to Kalshi `KXNFLGAME` markets, fetches 1-minute batch candlesticks, and returns a downsampled pregame timeline. The Preview tab polls that endpoint and draws a time-based two-line chart. Live and final pages keep the existing ESPN in-game win probability chart.

**Tech Stack:** FastAPI, Pydantic, httpx, pytest, React, React Query, Vitest.

## Global Constraints

- NFL preview only. NBA, WNBA, and MLB preview pages stay unchanged.
- The ESPN split bar is removed from the NFL Preview tab.
- Board title is **Predictions**. Header shows **Lines as of** the latest price time. No refresh button.
- Poll every 60 seconds while the browser tab is visible, and stop at scheduled kickoff.
- Prices come from live Kalshi `KXNFLGAME` markets, not scraper snapshots.
- Use 1-minute batch candlesticks, then downsample by time bucket to at most 1,000 points.
- Each team’s percent is that team’s own Kalshi price. Do not renormalize to 100.
- Empty scheduled series shows `Predictions unavailable`.
- Live and final games return `unavailable_reason: "not_pregame"`.
- Show a **Kalshi** attribution on the board.
- Alias list: `JAC`→`JAX`, `WAS`→`WSH`, `LA`→`LAR`. Live Kalshi tickers use `LAR`, `JAC`, and `WAS`.
- Match on America/New_York game date, with a 3-day fallback for postponed games.
- Midpoint only when both quotes exist, both are strictly between 0 and 1, and spread ≤ $0.10.
- Failed refresh returns the last successful payload. `kalshi_error` only when none is cached.
- HTTP responses use `Cache-Control: no-store`.
- Tests first. Do not commit unless the user asks.
- Do not add a charting or color library. Implement CIEDE2000 in the frontend.

## File map

- Modify: `backend/app/domains/nfl/schemas_game_detail.py` — add `alternate_color` on `NflGameDetailTeam`
- Modify: `backend/app/domains/nfl/game_detail.py` — map ESPN `alternateColor`
- Modify: `backend/tests/test_nfl_scheduled_preview.py` — assert alternate colors
- Create: `backend/app/domains/nfl/schemas_kalshi_prediction.py`
- Create: `backend/app/domains/nfl/kalshi_prediction.py` — match, price, merge, downsample, cache, fetch
- Create: `backend/tests/test_nfl_kalshi_prediction.py`
- Modify: `backend/app/domains/nfl/routes.py`
- Modify: `backend/app/openapi_export.py`
- Modify: `frontend/openapi.json`, `frontend/src/shared/lib/api.schema.d.ts`
- Modify: `frontend/src/shared/lib/api.ts`
- Modify: `frontend/src/features/nfl/game/types.ts`
- Modify: `frontend/src/features/nfl/game/mapNflGameDetail.ts`
- Modify: `frontend/src/features/nfl/game/testFixtures.ts`
- Create: `frontend/src/features/nfl/hooks/useNflKalshiPrediction.ts`
- Create: `frontend/src/features/nfl/game/nflPredictionColors.ts` and test
- Create: `frontend/src/features/nfl/game/NflKalshiPrediction.tsx` and test
- Modify: `frontend/src/features/nfl/game/NflPregameCenter.tsx` and test
- Modify: `frontend/src/pages/NflGameDetailPage.test.tsx` and other NFL game-detail fixtures that construct team objects
- Leave: `frontend/src/features/nfl/game/NflMatchupPrediction.tsx` unused by preview; delete only if nothing else imports it

Kickoff is not on the current NFL game-detail payload (`game_date` is a UTC date prefix). The prediction payload therefore includes `kickoff` as the ESPN ISO start time so the series and polling can stop at scheduled kickoff.

---

### Task 1: Expose ESPN alternate team colors

**Files:**
- Modify: `backend/app/domains/nfl/schemas_game_detail.py`
- Modify: `backend/app/domains/nfl/game_detail.py`
- Modify: `backend/tests/test_nfl_scheduled_preview.py`
- Modify: `frontend/src/features/nfl/game/types.ts`
- Modify: `frontend/src/features/nfl/game/mapNflGameDetail.ts`
- Modify: `frontend/src/features/nfl/game/testFixtures.ts`
- Modify: frontend NFL game-detail fixtures that build `away` / `home` objects

**Interfaces:**
- Produces: `NflGameDetailTeam.alternate_color: str | None`
- Produces: frontend `NflGameDetailTeam.alternateColor: string | null`

- [ ] **Step 1: Write the failing backend test**

In `backend/tests/test_nfl_scheduled_preview.py`:

```python
def test_scheduled_summary_maps_alternate_team_colors() -> None:
    detail = _detail()
    assert detail.away.color == "#021018"
    assert detail.home.color == "#06424d"
    assert detail.away.alternate_color == "#eb0028"
    assert detail.home.alternate_color == "#000000"
```

- [ ] **Step 2: Run the test and confirm it fails**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_scheduled_preview.py::test_scheduled_summary_maps_alternate_team_colors -v`

Expected: FAIL because `alternate_color` is missing.

- [ ] **Step 3: Map ESPN alternateColor**

Add `alternate_color: str | None = None` to `NflGameDetailTeam`. In `_team()`, set it from `team.get("alternateColor")` with the same `#` prefixing as `_color`. If ESPN omits it, store `None`.

- [ ] **Step 4: Re-run the backend test and confirm it passes**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_scheduled_preview.py::test_scheduled_summary_maps_alternate_team_colors -v`

Expected: PASS

- [ ] **Step 5: Update frontend types, mapper, and fixtures**

Add `alternateColor: string | null` to `NflGameDetailTeam`. Map `data.away.alternate_color ?? null`. Add `alternateColor: null` to every NFL team fixture until OpenAPI types are regenerated in Task 6. Existing tests must still compile.

- [ ] **Step 6: Run NFL frontend tests that construct game detail**

Run: `cd frontend && npx vitest run src/features/nfl src/pages/NflGameDetailPage.test.tsx`

Expected: PASS

---

### Task 2: Price, merge, and downsample Kalshi candles

**Files:**
- Create: `backend/app/domains/nfl/kalshi_prediction.py`
- Create: `backend/tests/test_nfl_kalshi_prediction.py`
- Use: `backend/tests/fixtures/kalshi_nfl_houphi_candlesticks.json.gz`

**Interfaces:**
- Produces: `candle_price(candle: dict) -> float | None` returning 0–1
- Produces: `merge_team_series(away: list[tuple[int, float]], home: list[tuple[int, float]]) -> list[tuple[int, float, float]]`
- Produces: `downsample_timeline(points: list[dict], *, limit: int = 1000) -> list[dict]`
- Produces: `append_flat_endpoint(points: list[dict], *, end_ts: int) -> list[dict]`
- Point dict keys: `ts`, `away_win_pct`, `home_win_pct`

- [ ] **Step 1: Write failing price and merge tests**

```python
def test_candle_price_prefers_close_then_previous_then_tight_midpoint() -> None:
    assert candle_price({"price": {"close_dollars": "0.76", "previous_dollars": "0.70"}}) == 0.76
    assert candle_price({"price": {"close_dollars": None, "previous_dollars": "0.70"}}) == 0.70
    assert candle_price({
        "price": {"close_dollars": None, "previous_dollars": None},
        "yes_bid": {"close_dollars": "0.48"},
        "yes_ask": {"close_dollars": "0.52"},
    }) == 0.50

def test_candle_price_rejects_wide_or_empty_book() -> None:
    assert candle_price({
        "price": {"close_dollars": None, "previous_dollars": None},
        "yes_bid": {"close_dollars": "0.00"},
        "yes_ask": {"close_dollars": "1.00"},
    }) is None

def test_merge_carries_the_missing_side_forward() -> None:
    merged = merge_team_series([(100, 0.74)], [(100, 0.26), (160, 0.25)])
    assert merged == [(100, 0.74, 0.26), (160, 0.74, 0.25)]
```

- [ ] **Step 2: Run those tests and confirm they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py::test_candle_price_prefers_close_then_previous_then_tight_midpoint backend/tests/test_nfl_kalshi_prediction.py::test_candle_price_rejects_wide_or_empty_book backend/tests/test_nfl_kalshi_prediction.py::test_merge_carries_the_missing_side_forward -v`

Expected: FAIL with import or name errors.

- [ ] **Step 3: Implement price and merge**

`candle_price` reads dollar fields as floats. Midpoint is allowed only when `0 < bid < 1`, `0 < ask < 1`, and `ask - bid <= 0.10`. `merge_team_series` walks the union of timestamps, carries the last usable price for each side, and starts at the first timestamp where both sides have a price. Convert to percents later in the payload builder: `round(price * 100, 4)` is fine; the UI rounds for display.

- [ ] **Step 4: Write failing downsample, as_of, and kickoff tests**

```python
def test_downsample_uses_time_buckets_and_keeps_extrema() -> None:
    points = [
        {"ts": i * 60, "away_win_pct": 50 + (i % 7), "home_win_pct": 50 - (i % 7)}
        for i in range(2500)
    ]
    sampled = downsample_timeline(points, limit=1000)
    assert len(sampled) <= 1000
    assert sampled[0]["ts"] == points[0]["ts"]
    assert sampled[-1]["ts"] == points[-1]["ts"]
    away_values = [point["away_win_pct"] for point in sampled]
    assert max(point["away_win_pct"] for point in points) in away_values
    assert min(point["away_win_pct"] for point in points) in away_values

def test_flat_endpoint_does_not_change_as_of() -> None:
    points = [{"ts": 100, "away_win_pct": 75.0, "home_win_pct": 25.0}]
    extended = append_flat_endpoint(points, end_ts=400)
    assert extended[-1] == {"ts": 400, "away_win_pct": 75.0, "home_win_pct": 25.0}
```

Also add a fixture test that loads `kalshi_nfl_houphi_candlesticks.json.gz`, confirms Houston and Philadelphia series are non-empty, and confirms omitted minutes exist.

- [ ] **Step 5: Implement downsample and flat endpoint**

Split `[first_ts, last_ts]` into at most `limit` equal time buckets. In each bucket keep the first point, last point, away min, away max, home min, and home max. Deduplicate by `ts` and sort. `append_flat_endpoint` copies the last percents to `end_ts` when `end_ts` is later.

- [ ] **Step 6: Run Task 2 tests and confirm they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py -v`

Expected: PASS for the Task 2 tests. Later-task tests may still be absent.

---

### Task 3: Match ESPN games to Kalshi NFL markets

**Files:**
- Modify: `backend/app/domains/nfl/kalshi_prediction.py`
- Modify: `backend/tests/test_nfl_kalshi_prediction.py`
- Use: `backend/tests/fixtures/kalshi_nfl_houphi_markets.json`
- Use: `backend/app/core/scraper_team_odds.py` alias helpers if they already encode the same list; otherwise keep one local alias map in `kalshi_prediction.py` with `JAC`→`JAX`, `WAS`→`WSH`, `LA`→`LAR`

**Interfaces:**
- Produces: `canonical_nfl_abbrev(value: str) -> str`
- Produces: `kalshi_event_parts(event_ticker: str) -> tuple[date, str, str] | None` returning New York date and canonical away/home
- Produces: `match_kalshi_event(*, away: str, home: str, kickoff: datetime, events: list[dict]) -> dict | None`
- Produces: `team_market_ticker(event_ticker: str, kalshi_abbrev: str) -> str`

- [ ] **Step 1: Write failing match tests**

```python
def test_houphi_fixture_maps_to_kalshi_event() -> None:
    markets = json.loads((FIXTURES / "kalshi_nfl_houphi_markets.json").read_text())["markets"]
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc),
        events=[{"event_ticker": markets[0]["event_ticker"], "markets": markets}],
    )
    assert matched["event_ticker"] == "KXNFLGAME-26DEC24HOUPHI"
    assert team_market_ticker(matched["event_ticker"], "HOU") == "KXNFLGAME-26DEC24HOUPHI-HOU"

def test_aliases_cover_jac_was_lar_and_all_32_teams() -> None:
    assert canonical_nfl_abbrev("JAC") == "JAX"
    assert canonical_nfl_abbrev("WAS") == "WSH"
    assert canonical_nfl_abbrev("LAR") == "LAR"
    assert canonical_nfl_abbrev("LA") == "LAR"

def test_postponed_game_matches_within_three_days() -> None:
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 26, 1, 15, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXNFLGAME-26DEC24HOUPHI", "markets": []}],
    )
    assert matched["event_ticker"] == "KXNFLGAME-26DEC24HOUPHI"
```

Add a table-driven test for all 32 ESPN abbreviations, including `JAX`, `WSH`, and `LAR`.

- [ ] **Step 2: Run match tests and confirm they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py -k "match or alias or postponed or houphi_fixture" -v`

Expected: FAIL

- [ ] **Step 3: Implement matching**

Parse event tickers with the existing Kalshi NFL shape `KXNFLGAME-26DEC24HOUPHI`. Convert ESPN kickoff to `America/New_York` date. Prefer exact date, else unique event within 3 days, else closest scheduled time. Build market tickers as `{event_ticker}-{kalshi_abbrev}` using Kalshi’s `JAC`/`WAS`/`LAR` forms when requesting candles.

- [ ] **Step 4: Re-run match tests and confirm they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py -k "match or alias or postponed or houphi_fixture" -v`

Expected: PASS

---

### Task 4: Fetch, cache, and serve the prediction route

**Files:**
- Create: `backend/app/domains/nfl/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/nfl/kalshi_prediction.py`
- Modify: `backend/app/domains/nfl/routes.py`
- Modify: `backend/tests/test_nfl_kalshi_prediction.py`

**Interfaces:**
- Produces: `GET /api/nfl/games/{espn_event_id}/kalshi-prediction` → `NflKalshiPrediction`
- Fields: `espn_event_id`, `source_label`, `kickoff`, `as_of`, `away_win_pct`, `home_win_pct`, `timeline`, `unavailable_reason`
- Consumes: `get_game_detail(espn_event_id)`
- Kalshi base: `https://api.elections.kalshi.com/trade-api/v2`
- Batch path: `/markets/candlesticks?market_tickers=...&start_ts=...&end_ts=...&period_interval=1`

- [ ] **Step 1: Write failing route tests**

```python
def test_kalshi_prediction_route_404_for_invalid_id() -> None:
    response = client.get("/api/nfl/games/bad-id/kalshi-prediction")
    assert response.status_code == 404
    assert response.json()["detail"] == "Game not found"
    assert response.headers["cache-control"] == "no-store"

def test_kalshi_prediction_route_502_when_espn_fails() -> None:
    with patch(
        "app.domains.nfl.routes.get_kalshi_prediction",
        new=AsyncMock(side_effect=RuntimeError("espn down")),
    ):
        response = client.get("/api/nfl/games/401873140/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"

def test_live_game_returns_not_pregame() -> None:
    with patch(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        new=AsyncMock(return_value=live_detail()),
    ):
        payload = asyncio.run(get_kalshi_prediction("401873140"))
    assert payload.unavailable_reason == "not_pregame"
    assert payload.timeline == []
    assert payload.as_of is None

def test_failed_refresh_returns_last_success() -> None:
    first = asyncio.run(get_kalshi_prediction("401873140"))
    assert first.unavailable_reason is None
    with patch(
        "app.domains.nfl.kalshi_prediction.fetch_kalshi_candles",
        new=AsyncMock(side_effect=TimeoutError("kalshi")),
    ):
        second = asyncio.run(get_kalshi_prediction("401873140"))
    assert second.timeline == first.timeline
    assert second.as_of == first.as_of

def test_simultaneous_requests_share_one_kalshi_fetch() -> None:
    calls = {"n": 0}

    async def counted_fetch(*args, **kwargs):
        calls["n"] += 1
        await asyncio.sleep(0.05)
        return candle_fixture()

    async def run_both():
        with patch(
            "app.domains.nfl.kalshi_prediction.fetch_kalshi_candles",
            new=counted_fetch,
        ):
            await asyncio.gather(
                get_kalshi_prediction("401873140"),
                get_kalshi_prediction("401873140"),
            )

    asyncio.run(run_both())
    assert calls["n"] == 1
```

Mock ESPN game detail and Kalshi HTTP with the Texans–Eagles fixtures. `live_detail()` is the scheduled fixture with `status="live"`. Cover `no_market`, `no_prices`, `kalshi_error` with no cache, page-boundary dedupe, kickoff cutoff, and 3-day paging.

- [ ] **Step 2: Run route tests and confirm they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py -v`

Expected: FAIL on missing route or schema.

- [ ] **Step 3: Implement fetch, cache, and route**

`get_kalshi_prediction(espn_event_id)`:

1. Load game detail. Invalid id raises `LookupError`. ESPN failure raises.
2. If status != `scheduled`, return empty payload with `not_pregame`.
3. Fetch open `KXNFLGAME` markets, match the event, resolve both tickers.
4. Page from market `open_time` to `min(now, kickoff)` in 3-day windows, in parallel, 10-second overall timeout.
5. Deduplicate, price, merge, downsample, append flat endpoint.
6. `as_of` is the latest usable emitted candle from either team, not a carried omitted minute and not the flat endpoint.
7. Cache success 60s, failure 15s, reuse candles older than 15 minutes, share in-flight fetches, evict after kickoff.
8. On refresh failure, return the last success unchanged.

Route errors match game detail: 404 `Game not found`, 502 `NFL game is temporarily unavailable`. Empty scheduled cases return 200. Set `Cache-Control: no-store`. Log `no_market`, `no_prices`, `kalshi_error`, and `not_pregame` separately.

- [ ] **Step 4: Run backend prediction tests and confirm they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py backend/tests/test_nfl_scheduled_preview.py -v`

Expected: PASS

---

### Task 5: Color selection for the two chart lines

**Files:**
- Create: `frontend/src/features/nfl/game/nflPredictionColors.ts`
- Create: `frontend/src/features/nfl/game/nflPredictionColors.test.ts`

**Interfaces:**
- Produces: `predictionLineColors({ away, home }) -> { awayStroke: string; homeStroke: string; homeDashed: boolean }`
- Team input: `{ color: string; alternateColor: string | null }`

- [ ] **Step 1: Write failing color tests**

```ts
it("keeps lightened Texans and Eagles hues solid", () => {
  const colors = predictionLineColors({
    away: { color: "#021018", alternateColor: "#eb0028" },
    home: { color: "#06424d", alternateColor: "#000000" },
  });
  expect(colors.homeDashed).toBe(false);
});

it("dashes the home line only when no primary or alternate pair reaches CIEDE2000 10", () => {
  const colors = predictionLineColors({
    away: { color: "#002244", alternateColor: "#002244" },
    home: { color: "#002244", alternateColor: "#002244" },
  });
  expect(colors.homeDashed).toBe(true);
});
```

- [ ] **Step 2: Run the color tests and confirm they fail**

Run: `cd frontend && npx vitest run src/features/nfl/game/nflPredictionColors.test.ts`

Expected: FAIL

- [ ] **Step 3: Implement lighten, CIEDE2000, and fallback order**

Lighten any stroke with relative luminance below 0.15 by mixing toward white. Compare CIEDE2000. If below 10, try home alternate, then away alternate, with the same lightening. If still below 10, set `homeDashed: true`.

- [ ] **Step 4: Re-run color tests and confirm they pass**

Run: `cd frontend && npx vitest run src/features/nfl/game/nflPredictionColors.test.ts`

Expected: PASS

---

### Task 6: Predictions chart, hook, and preview wiring

**Files:**
- Modify: `backend/app/openapi_export.py`
- Modify: `frontend/openapi.json`
- Modify: `frontend/src/shared/lib/api.schema.d.ts`
- Modify: `frontend/src/shared/lib/api.ts`
- Create: `frontend/src/features/nfl/hooks/useNflKalshiPrediction.ts`
- Create: `frontend/src/features/nfl/game/NflKalshiPrediction.tsx`
- Create: `frontend/src/features/nfl/game/NflKalshiPrediction.test.tsx`
- Modify: `frontend/src/features/nfl/game/NflPregameCenter.tsx`
- Modify: `frontend/src/features/nfl/game/NflPregameCenter.test.tsx`
- Modify: `frontend/src/pages/NflGameDetailPage.test.tsx`

**Interfaces:**
- Produces: `fetchNflKalshiPrediction(espnEventId: string)`
- Produces: `useNflKalshiPrediction({ espnEventId, kickoff, enabled })`
- Consumes: Task 5 `predictionLineColors`

- [ ] **Step 1: Write failing chart and preview tests**

`NflKalshiPrediction.test.tsx` should cover:

- heading **Predictions**, **Kalshi**, both percents, and `Lines as of`
- `Lines as of Dec 22, 1:21 PM` when `as_of` is not today
- `Loading predictions`
- `Predictions unavailable` for an empty timeline
- points positioned by `ts`, not index: two points 10 minutes apart and a third 50 minutes later must not be evenly spaced
- last good chart remains if a later query errors

`NflPregameCenter.test.tsx` should look for **Predictions** under Odds, not **Matchup prediction**.

- [ ] **Step 2: Run those tests and confirm they fail**

Run: `cd frontend && npx vitest run src/features/nfl/game/NflKalshiPrediction.test.tsx src/features/nfl/game/NflPregameCenter.test.tsx`

Expected: FAIL

- [ ] **Step 3: Export OpenAPI and add the fetch helper**

Add `/api/nfl/games/{espn_event_id}/kalshi-prediction` to `REQUIRED_NFL_PATHS`. Export OpenAPI, then run `cd frontend && npm run generate:api`. Add `fetchNflKalshiPrediction` in `frontend/src/shared/lib/api.ts`.

- [ ] **Step 4: Implement the hook and chart**

`useNflKalshiPrediction` polls every 60s while enabled, `document.visibilityState === "visible"`, and now is before `kickoff`. Use React Query `placeholderData` / previous data so a failed poll keeps the last success.

`NflKalshiPrediction` draws an SVG with x = `(ts - minTs) / (maxTs - minTs)`, y from the padded min/max percents, team marks, **Now**, and dashed home stroke when Task 5 says so. Display whole-number percents.

- [ ] **Step 5: Replace the preview bar**

In `NflPregameCenter`, render `NflKalshiPrediction` where `NflMatchupPrediction` is today. Do not fetch Kalshi on team tabs. NBA/WNBA/MLB files stay unchanged.

- [ ] **Step 6: Run frontend tests**

Run: `cd frontend && npx vitest run src/features/nfl src/pages/NflGameDetailPage.test.tsx src/features/basketball/game/MatchupPrediction.test.tsx src/features/mlb/game/MlbMatchupPrediction.test.tsx`

Expected: PASS. Basketball and MLB still show **Matchup prediction**.

---

### Task 7: Verify the Texans–Eagles preview in the browser

**Files:**
- None, unless verification finds a bug

- [ ] **Step 1: Start API and frontend if they are not already running**

API: `cd backend && PYTHONPATH=..:. .venv/bin/uvicorn app.main:app --reload --port 8000`

Site: `cd frontend && npm run dev`

- [ ] **Step 2: Open the scheduled preview**

Open `http://localhost:5173/nfl/games/401873140`. Confirm Preview shows **Predictions** under Odds, both team lines, current percents, **Lines as of**, and **Kalshi**. Confirm the ESPN split bar is gone. Confirm team tabs still load. Confirm a live or final NFL game still shows the in-game win probability chart.

- [ ] **Step 3: Run the focused backend and frontend suites once more**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py backend/tests/test_nfl_scheduled_preview.py -v`

Run: `cd frontend && npx vitest run src/features/nfl src/pages/NflGameDetailPage.test.tsx`

Expected: PASS
