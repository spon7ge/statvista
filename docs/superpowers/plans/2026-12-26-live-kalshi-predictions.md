# Live and Final Kalshi Predictions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace ESPN win probability on NBA, WNBA, NFL, and MLB live and final pages with the preview Kalshi Predictions box, charting in-game Kalshi prices by quarter or inning.

**Architecture:** Keep the existing `GET /api/{league}/games/{id}/kalshi-prediction` routes. Scheduled games keep the current pregame series. Live, halftime, and final games fetch Kalshi 1-minute candles from game start through now or the last usable final price, and return `period_markers` from play timestamps. Live and final Summary mount the existing Predictions components in the old win-probability slot.

**Tech Stack:** FastAPI, Pydantic, httpx, pytest, React, React Query, Vitest.

## Global Constraints

- All four leagues: NBA, WNBA, NFL, and MLB.
- Live, halftime, and final Summary pages use the Predictions box. Halftime counts as in-game.
- Preview pages stay unchanged: 3-day Kalshi history, date labels, polling until kickoff.
- Board title stays **Predictions**. Header shows **Lines as of** the latest price time. No refresh button.
- Live chart plots in-game Kalshi prices only. Do not continue the 3-day pregame history onto the live chart.
- Each team’s percent is that team’s own Kalshi price. Do not renormalize to 100. Display whole numbers.
- Empty series shows `Predictions unavailable`. Do not fall back to ESPN win probability.
- Show a **Kalshi** attribution on the board.
- Series tickers stay `KXNBAGAME`, `KXWNBAGAME`, `KXNFLGAME`, `KXMLBGAME`.
- Live and halftime match `status=open`. Final matches `open`, then `closed`, then `settled`.
- NBA/WNBA/NFL game start and markers use ESPN play `wallclock`. MLB uses Stats API `about.startTime`, then ESPN MLB `wallclock`.
- Missing play timestamps: plot from kickoff and return `period_markers: []`. Do not infer quarter lengths from the clock.
- Live/halftime success cache: 60 seconds. Final success cache: 15 minutes. Failure cache: 15 seconds.
- Live and final responses do not return `unavailable_reason: "not_pregame"`. Keep that literal on the schema.
- HTTP responses use `Cache-Control: no-store`.
- Tests first. Do not commit unless the user asks.
- Do not add a charting library.

## File map

- Modify: `backend/app/domains/nba/schemas_kalshi_prediction.py` — add `NbaKalshiPeriodMarker` and `period_markers`
- Modify: `backend/app/domains/nba/kalshi_prediction.py` — live window, markers, closed-market match, cache by status
- Modify: `backend/tests/test_nba_kalshi_prediction.py`
- Modify: `backend/app/domains/wnba/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/wnba/kalshi_prediction.py`
- Modify: `backend/tests/test_wnba_kalshi_prediction.py`
- Modify: `backend/app/domains/nfl/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/nfl/kalshi_prediction.py`
- Modify: `backend/tests/test_nfl_kalshi_prediction.py`
- Modify: `backend/app/domains/mlb/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/mlb/kalshi_prediction.py`
- Modify: `backend/tests/test_mlb_kalshi_prediction.py`
- Modify: `frontend/openapi.json`, `frontend/src/shared/lib/api.schema.d.ts` via export
- Modify: `frontend/src/features/basketball/hooks/useNbaKalshiPrediction.ts` and test
- Modify: `frontend/src/features/basketball/hooks/useWnbaKalshiPrediction.ts`
- Modify: `frontend/src/features/nfl/hooks/useNflKalshiPrediction.ts` and test
- Modify: `frontend/src/features/mlb/hooks/useMlbKalshiPrediction.ts`
- Modify: `frontend/src/features/basketball/game/NbaKalshiPrediction.tsx` and test
- Modify: `frontend/src/features/basketball/game/WnbaKalshiPrediction.tsx` and test
- Modify: `frontend/src/features/nfl/game/NflKalshiPrediction.tsx` and test
- Modify: `frontend/src/features/mlb/game/MlbKalshiPrediction.tsx`
- Modify: `frontend/src/features/basketball/game/NbaInGameCenter.tsx`
- Modify: `frontend/src/features/basketball/game/WnbaInGameCenter.tsx`
- Modify: `frontend/src/features/nfl/game/NflLiveCenter.tsx`
- Modify: `frontend/src/features/mlb/game/MlbLiveCenter.tsx`
- Modify: `frontend/src/features/mlb/game/MlbFinalCenter.tsx`
- Modify: `frontend/src/features/basketball/game/NbaLiveCenter.test.tsx`
- Modify: `frontend/src/features/basketball/game/WnbaLiveCenter.test.tsx`
- Modify: `frontend/src/features/nfl/game/NflLiveCenter.test.tsx`
- Modify: `frontend/src/features/mlb/game/MlbLiveCenter.test.tsx`
- Modify: `frontend/src/features/mlb/game/MlbFinalCenter.test.tsx`
- Modify: `frontend/src/app/AppRouter.test.tsx`
- Leave: ESPN `win_probability` on game-detail payloads
- Leave: `WinProbabilityPanel.tsx`, `LiveWinProbability.tsx`, `MlbWinProbability.tsx` unused by live/final Summary; delete only if nothing else imports them

`get_kalshi_prediction` currently has only `NbaGameDetail`, which drops ESPN `wallclock`. Live marker extraction calls `fetch_espn_summary` again. Tests already mock `app.domains.nba.game_detail.fetch_espn_summary`; also patch `app.domains.nba.kalshi_prediction.fetch_espn_summary` after that import is added.

---

### Task 1: NBA period markers and payload field

**Files:**
- Modify: `backend/app/domains/nba/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/nba/kalshi_prediction.py`
- Modify: `backend/tests/test_nba_kalshi_prediction.py`

**Interfaces:**
- Produces: `NbaKalshiPeriodMarker(label: str, start_ts: int)`
- Produces: `NbaKalshiPrediction.period_markers: list[NbaKalshiPeriodMarker]`
- Produces: `basketball_period_label(period: int) -> str`
- Produces: `espn_period_markers(payload: dict) -> list[dict]`
- Produces: `espn_game_start_ts(payload: dict, kickoff_ts: int) -> int`

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_nba_kalshi_prediction.py`:

```python
from app.domains.nba.kalshi_prediction import (
    basketball_period_label,
    espn_game_start_ts,
    espn_period_markers,
)


def test_basketball_period_label_uses_quarters_then_overtime() -> None:
    assert basketball_period_label(1) == "Q1"
    assert basketball_period_label(4) == "Q4"
    assert basketball_period_label(5) == "OT"
    assert basketball_period_label(6) == "OT2"


def test_espn_period_markers_use_first_wallclock_of_each_started_period() -> None:
    payload = {
        "plays": [
            {"period": {"number": 1}, "wallclock": "2026-12-24T00:35:00Z"},
            {"period": {"number": 1}, "wallclock": "2026-12-24T00:36:00Z"},
            {"period": {"number": 2}, "wallclock": "2026-12-24T01:05:00Z"},
        ]
    }
    assert espn_period_markers(payload) == [
        {"label": "Q1", "start_ts": int(datetime(2026, 12, 24, 0, 35, tzinfo=timezone.utc).timestamp())},
        {"label": "Q2", "start_ts": int(datetime(2026, 12, 24, 1, 5, tzinfo=timezone.utc).timestamp())},
    ]


def test_espn_period_markers_empty_without_wallclock() -> None:
    payload = {"plays": [{"period": {"number": 1}, "clock": {"displayValue": "11:40"}}]}
    assert espn_period_markers(payload) == []


def test_espn_game_start_falls_back_to_kickoff() -> None:
    assert espn_game_start_ts({"plays": []}, KICKOFF_TS) == KICKOFF_TS
```

Also update any existing scheduled success assertion that constructs `NbaKalshiPrediction` only if tests compare full models. Existing route tests that read JSON should assert `period_markers == []` after Task 2; for this task, add:

```python
def test_empty_payload_includes_period_markers() -> None:
    from app.domains.nba.kalshi_prediction import _empty_payload
    payload = _empty_payload(scheduled_detail(), reason="no_market")
    assert payload.period_markers == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_nba_kalshi_prediction.py::test_basketball_period_label_uses_quarters_then_overtime backend/tests/test_nba_kalshi_prediction.py::test_espn_period_markers_use_first_wallclock_of_each_started_period backend/tests/test_nba_kalshi_prediction.py::test_empty_payload_includes_period_markers -v`

Expected: FAIL with import error or missing `period_markers`

- [ ] **Step 3: Write minimal implementation**

In `backend/app/domains/nba/schemas_kalshi_prediction.py` add:

```python
class NbaKalshiPeriodMarker(BaseModel):
    model_config = _RESPONSE_CONFIG

    label: str
    start_ts: int
```

Add to `NbaKalshiPrediction`:

```python
    period_markers: list[NbaKalshiPeriodMarker] = []
```

In `backend/app/domains/nba/kalshi_prediction.py` add:

```python
def basketball_period_label(period: int) -> str:
    if period <= 4:
        return f"Q{period}"
    if period == 5:
        return "OT"
    return f"OT{period - 4}"


def _play_wallclock_ts(play: dict) -> int | None:
    parsed = _parse_datetime(play.get("wallclock"))
    if parsed is None:
        return None
    return int(parsed.timestamp())


def espn_game_start_ts(payload: dict, kickoff_ts: int) -> int:
    stamps = [
        ts
        for play in (payload.get("plays") or [])
        if isinstance(play, dict)
        for ts in [_play_wallclock_ts(play)]
        if ts is not None
    ]
    return min(stamps) if stamps else kickoff_ts


def espn_period_markers(payload: dict) -> list[dict]:
    first_by_period: dict[int, int] = {}
    for play in payload.get("plays") or []:
        if not isinstance(play, dict):
            continue
        period = int((play.get("period") or {}).get("number") or 0)
        ts = _play_wallclock_ts(play)
        if period < 1 or ts is None:
            continue
        first_by_period[period] = min(ts, first_by_period.get(period, ts))
    return [
        {"label": basketball_period_label(period), "start_ts": first_by_period[period]}
        for period in sorted(first_by_period)
    ]
```

Update `_empty_payload` and `_build_success_payload` to pass `period_markers=[]` until Task 2 fills live markers. Import `NbaKalshiPeriodMarker` if success payloads construct marker models.

- [ ] **Step 4: Run tests to verify they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_nba_kalshi_prediction.py -k "period_label or period_markers or game_start or empty_payload_includes" -v`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/domains/nba/schemas_kalshi_prediction.py backend/app/domains/nba/kalshi_prediction.py backend/tests/test_nba_kalshi_prediction.py
git commit -m "feat: add NBA Kalshi period marker helpers"
```

Skip this commit unless the user asks.

---

### Task 2: NBA live and final Kalshi series

**Files:**
- Modify: `backend/app/domains/nba/kalshi_prediction.py`
- Modify: `backend/tests/test_nba_kalshi_prediction.py`

**Interfaces:**
- Consumes: `espn_game_start_ts`, `espn_period_markers`, `fetch_espn_summary`
- Produces: `get_kalshi_prediction` returns an in-game timeline for `live`, `halftime`, and `final`
- Produces: `fetch_kalshi_markets(status: str) -> list[dict]`

- [ ] **Step 1: Write the failing tests**

Replace `test_live_game_returns_not_pregame` and add live helpers. Keep the existing autouse scheduled mocks; live tests override them.

```python
LIVE_NOW = datetime(2026, 12, 24, 1, 20, tzinfo=timezone.utc)
Q1_START = "2026-12-24T00:35:00Z"
Q2_START = "2026-12-24T01:05:00Z"
Q1_START_TS = int(datetime(2026, 12, 24, 0, 35, tzinfo=timezone.utc).timestamp())
Q2_START_TS = int(datetime(2026, 12, 24, 1, 5, tzinfo=timezone.utc).timestamp())


def live_summary_payload(*, period: int = 2) -> dict:
    payload = _scheduled_payload()
    competition = payload["header"]["competitions"][0]
    competition["status"] = {
        "period": period,
        "displayClock": "6:12",
        "type": {
            "state": "in",
            "completed": False,
            "name": "STATUS_IN_PROGRESS",
            "shortDetail": f"Q{period} 6:12",
            "detail": f"Q{period} 6:12",
        },
    }
    payload["plays"] = [
        {"id": "1", "period": {"number": 1}, "clock": {"displayValue": "11:40"}, "wallclock": Q1_START, "text": "tip"},
        {"id": "2", "period": {"number": 2}, "clock": {"displayValue": "11:50"}, "wallclock": Q2_START, "text": "q2"},
    ]
    return payload


def test_live_game_returns_ingame_timeline_and_started_period_markers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= Q1_START_TS
    assert [marker.label for marker in payload.period_markers] == ["Q1", "Q2"]
    assert payload.period_markers[0].start_ts == Q1_START_TS
    assert payload.period_markers[1].start_ts == Q2_START_TS


def test_live_q2_omits_later_period_markers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.domains.nba.kalshi_prediction.get_game_detail", AsyncMock(return_value=live_detail()))
    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert "Q3" not in [marker.label for marker in payload.period_markers]
    assert "Q4" not in [marker.label for marker in payload.period_markers]


def test_live_missing_wallclock_returns_timeline_and_empty_markers(monkeypatch: pytest.MonkeyPatch) -> None:
    summary = live_summary_payload()
    for play in summary["plays"]:
        play.pop("wallclock", None)
    monkeypatch.setattr("app.domains.nba.kalshi_prediction.get_game_detail", AsyncMock(return_value=live_detail()))
    monkeypatch.setattr("app.domains.nba.kalshi_prediction.fetch_espn_summary", AsyncMock(return_value=summary))
    monkeypatch.setattr("app.domains.nba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.timeline
    assert payload.timeline[0].ts >= KICKOFF_TS
    assert payload.period_markers == []


def test_scheduled_prediction_still_freezes_at_kickoff_and_has_empty_markers() -> None:
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.period_markers == []
    assert payload.timeline[-1].ts <= KICKOFF_TS
```

Add a final-game test that makes the mock HTTP handler return no open markets and return the HOU/PHI markets when `status` is `closed`:

```python
def test_final_game_matches_closed_markets(monkeypatch: pytest.MonkeyPatch, _mock_prediction_io) -> None:
    closed = _markets_fixture()
    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/markets"):
            if query.get("status") == "open":
                return httpx.Response(200, json={"markets": []})
            if query.get("status") == "closed":
                return httpx.Response(200, json=closed)
            return httpx.Response(200, json={"markets": []})
        return _mock_prediction_io.handler(request)

    transport = httpx.MockTransport(handler)

    class _Client(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("app.domains.nba.kalshi_prediction.httpx.AsyncClient", _Client)
    final = live_detail().model_copy(update={"status": "final"})
    monkeypatch.setattr("app.domains.nba.kalshi_prediction.get_game_detail", AsyncMock(return_value=final))
    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction._utc_now",
        lambda: datetime(2026, 12, 24, 3, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_nba_kalshi_prediction.py::test_live_game_returns_ingame_timeline_and_started_period_markers backend/tests/test_nba_kalshi_prediction.py::test_final_game_matches_closed_markets -v`

Expected: FAIL because live games still return `not_pregame`

- [ ] **Step 3: Write minimal implementation**

In `backend/app/domains/nba/kalshi_prediction.py`:

1. Import `fetch_espn_summary` from `app.domains.nba.game_detail`.
2. Add `_FINAL_TTL_SECONDS = 15 * 60`.
3. Rename or generalize market fetch:

```python
async def fetch_kalshi_markets(status: str) -> list[dict]:
    markets: list[dict] = []
    cursor: str | None = None
    async with httpx.AsyncClient(timeout=KALSHI_TIMEOUT_SECONDS) as client:
        for _ in range(_MAX_MARKET_PAGES):
            params: dict[str, str] = {
                "series_ticker": "KXNBAGAME",
                "status": status,
            }
            if cursor:
                params["cursor"] = cursor
            response = await client.get(f"{KALSHI_BASE_URL}/markets", params=params)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise RuntimeError("Kalshi markets response was not an object")
            page = payload.get("markets")
            if isinstance(page, list):
                markets.extend(row for row in page if isinstance(row, dict))
            next_cursor = str(payload.get("cursor") or "").strip()
            if not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor
    return markets


async def fetch_open_kalshi_markets() -> list[dict]:
    return await fetch_kalshi_markets("open")
```

4. Keep `_load_kalshi_prediction` for scheduled games, with `end_ts = min(now_ts, kickoff_ts)` and `period_markers=[]`.
5. Add `_match_markets_for_status(detail, statuses: tuple[str, ...])` that tries each status until `match_kalshi_event` succeeds.
6. Add `_load_live_kalshi_prediction(detail)`:
   - `summary = await fetch_espn_summary(detail.espn_event_id)`
   - `start_ts = espn_game_start_ts(summary, kickoff_ts)`
   - statuses = `("open",)` for live/halftime, `("open", "closed", "settled")` for final
   - fetch candles from `start_ts` through `now_ts` for live/halftime
   - for final, fetch through `now_ts`, then set window end to the last usable candle ts at or after `start_ts`
   - drop timeline points with `ts < start_ts`
   - `period_markers = espn_period_markers(summary)` filtered to markers whose `start_ts` is inside `[timeline[0].ts, timeline[-1].ts]`
   - success TTL 60s for live/halftime, 900s for final
7. Change `get_kalshi_prediction`:

```python
    if detail.status == "scheduled":
        # existing cache + _refresh_kalshi_prediction path
        ...
    if detail.status in {"live", "halftime", "final"}:
        entry = _cache.get(espn_event_id) or {}
        if entry.get("status") != detail.status:
            _evict_prediction_cache(espn_event_id)
        # same success/retry/failure cache checks as pregame, then refresh via _load_live_kalshi_prediction
        ...
    logger.info("kalshi prediction unavailable: not_pregame espn_event_id=%s", espn_event_id)
    return _empty_payload(detail, reason="not_pregame")
```

Store `entry["status"] = detail.status` on success. Do not return `not_pregame` for live, halftime, or final.

- [ ] **Step 4: Run tests to verify they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_nba_kalshi_prediction.py -v`

Expected: PASS. Existing pregame tests still pass. `test_live_game_returns_not_pregame` is gone.

- [ ] **Step 5: Commit**

```bash
git add backend/app/domains/nba/kalshi_prediction.py backend/tests/test_nba_kalshi_prediction.py
git commit -m "feat: serve NBA live Kalshi prediction timelines"
```

Skip this commit unless the user asks.

---

### Task 3: WNBA live and final Kalshi series

**Files:**
- Modify: `backend/app/domains/wnba/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/wnba/kalshi_prediction.py`
- Modify: `backend/tests/test_wnba_kalshi_prediction.py`

**Interfaces:**
- Produces: `WnbaKalshiPeriodMarker`, `WnbaKalshiPrediction.period_markers`
- Produces: `espn_period_markers`, `espn_game_start_ts`, `basketball_period_label` in the WNBA module
- Consumes: WNBA `fetch_espn_summary` / `get_game_detail`

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_wnba_kalshi_prediction.py`, add the NBA Task 1 helper tests and Task 2 live/final tests using WNBA imports, `KXWNBAGAME` tickers, and the WNBA event id already used in that file. Include:

```python
def test_live_game_returns_ingame_timeline_and_started_period_markers(...):
    ...
    assert payload.unavailable_reason is None
    assert [marker.label for marker in payload.period_markers] == ["Q1", "Q2"]

def test_final_game_matches_closed_markets(...):
    ...
    assert payload.unavailable_reason is None

def test_scheduled_prediction_still_freezes_at_kickoff_and_has_empty_markers():
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.period_markers == []
```

Replace `test_live_game_returns_not_pregame`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_wnba_kalshi_prediction.py::test_live_game_returns_ingame_timeline_and_started_period_markers -v`

Expected: FAIL with `not_pregame` or missing `period_markers`

- [ ] **Step 3: Write minimal implementation**

Apply the same schema and live-path changes as Tasks 1–2 to the WNBA files. Use `series_ticker: "KXWNBAGAME"`. Import WNBA `fetch_espn_summary`. Keep WNBA alias matching unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_wnba_kalshi_prediction.py -v`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/domains/wnba/schemas_kalshi_prediction.py backend/app/domains/wnba/kalshi_prediction.py backend/tests/test_wnba_kalshi_prediction.py
git commit -m "feat: serve WNBA live Kalshi prediction timelines"
```

Skip this commit unless the user asks.

---

### Task 4: NFL live and final Kalshi series

**Files:**
- Modify: `backend/app/domains/nfl/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/nfl/kalshi_prediction.py`
- Modify: `backend/tests/test_nfl_kalshi_prediction.py`

**Interfaces:**
- Produces: `NflKalshiPeriodMarker`, `NflKalshiPrediction.period_markers`
- Produces: NFL `espn_period_markers` using `Q1`–`Q4`, `OT`, `OT2`
- Consumes: NFL `fetch_espn_summary`

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_nfl_kalshi_prediction.py` add the same live/final/pregame marker tests as Task 2, using the NFL event id and scheduled fixture already in that file. NFL period labels are still `Q1`–`Q4` and `OT`.

```python
def test_live_game_returns_ingame_timeline_and_started_period_markers(...):
    assert [marker.label for marker in payload.period_markers] == ["Q1", "Q2"]

def test_final_game_matches_closed_markets(...):
    assert payload.timeline

def test_live_missing_wallclock_returns_timeline_and_empty_markers(...):
    assert payload.period_markers == []
```

Replace `test_live_game_returns_not_pregame`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py::test_live_game_returns_ingame_timeline_and_started_period_markers -v`

Expected: FAIL with `not_pregame` or missing `period_markers`

- [ ] **Step 3: Write minimal implementation**

Apply the NBA Task 1–2 live path to NFL. Use `series_ticker: "KXNFLGAME"`. Keep NFL aliases `JAC`→`JAX`, `WAS`→`WSH`, `LA`→`LAR`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_kalshi_prediction.py -v`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/domains/nfl/schemas_kalshi_prediction.py backend/app/domains/nfl/kalshi_prediction.py backend/tests/test_nfl_kalshi_prediction.py
git commit -m "feat: serve NFL live Kalshi prediction timelines"
```

Skip this commit unless the user asks.

---

### Task 5: MLB live and final Kalshi series

**Files:**
- Modify: `backend/app/domains/mlb/schemas_kalshi_prediction.py`
- Modify: `backend/app/domains/mlb/kalshi_prediction.py`
- Modify: `backend/tests/test_mlb_kalshi_prediction.py`

**Interfaces:**
- Produces: `MlbKalshiPeriodMarker`, `MlbKalshiPrediction.period_markers`
- Produces: `mlb_inning_markers(feed: dict) -> list[dict]`
- Produces: `mlb_game_start_ts(feed: dict, kickoff_ts: int) -> int`
- Consumes: `fetch_mlb_live_feed` from `app.domains.mlb.game_detail`

- [ ] **Step 1: Write the failing tests**

```python
from app.domains.mlb.kalshi_prediction import mlb_game_start_ts, mlb_inning_markers

def test_mlb_inning_markers_use_first_top_start_time() -> None:
    feed = {
        "liveData": {
            "plays": {
                "allPlays": [
                    {"about": {"inning": 1, "halfInning": "top", "startTime": "2026-08-02T23:25:00Z"}},
                    {"about": {"inning": 1, "halfInning": "bottom", "startTime": "2026-08-02T23:40:00Z"}},
                    {"about": {"inning": 2, "halfInning": "top", "startTime": "2026-08-02T23:55:00Z"}},
                ]
            }
        }
    }
    assert mlb_inning_markers(feed) == [
        {"label": "1", "start_ts": int(datetime(2026, 8, 2, 23, 25, tzinfo=timezone.utc).timestamp())},
        {"label": "2", "start_ts": int(datetime(2026, 8, 2, 23, 55, tzinfo=timezone.utc).timestamp())},
    ]


def test_live_game_returns_ingame_timeline_and_started_inning_markers(...):
    assert payload.unavailable_reason is None
    assert [marker.label for marker in payload.period_markers] == ["1", "2"]


def test_final_game_matches_closed_markets(...):
    assert payload.timeline
```

Replace `test_live_game_returns_not_pregame`. Live MLB tests must patch `get_mlb_game_detail` to a live/final detail and patch `fetch_mlb_live_feed` to a feed whose `allPlays` include `about.startTime`. If Stats API start times are absent, the implementation falls back to ESPN MLB summary `wallclock`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_mlb_kalshi_prediction.py::test_mlb_inning_markers_use_first_top_start_time backend/tests/test_mlb_kalshi_prediction.py::test_live_game_returns_ingame_timeline_and_started_inning_markers -v`

Expected: FAIL with import error or `not_pregame`

- [ ] **Step 3: Write minimal implementation**

Add MLB schema `period_markers`. Implement:

```python
def mlb_inning_markers(feed: dict) -> list[dict]:
    plays = (((feed.get("liveData") or {}).get("plays") or {}).get("allPlays") or [])
    first_by_inning: dict[int, int] = {}
    for play in plays:
        if not isinstance(play, dict):
            continue
        about = play.get("about") if isinstance(play.get("about"), dict) else {}
        inning = int(about.get("inning") or 0)
        parsed = _parse_datetime(about.get("startTime"))
        if inning < 1 or parsed is None:
            continue
        ts = int(parsed.timestamp())
        if about.get("halfInning") == "top" or inning not in first_by_inning:
            first_by_inning[inning] = min(ts, first_by_inning.get(inning, ts))
    return [{"label": str(inning), "start_ts": first_by_inning[inning]} for inning in sorted(first_by_inning)]
```

Live load uses `await fetch_mlb_live_feed(detail.mlb_game_pk)`. If `mlb_inning_markers` is empty, fetch ESPN MLB summary when an event id is available and reuse `espn_period_markers` with labels `str(period)`. Game start is the earliest start timestamp, else scheduled first pitch. Series ticker stays `KXMLBGAME`. Final matching tries `open`, `closed`, `settled`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_mlb_kalshi_prediction.py -v`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/domains/mlb/schemas_kalshi_prediction.py backend/app/domains/mlb/kalshi_prediction.py backend/tests/test_mlb_kalshi_prediction.py
git commit -m "feat: serve MLB live Kalshi prediction timelines"
```

Skip this commit unless the user asks.

---

### Task 6: Export OpenAPI period markers

**Files:**
- Modify: `frontend/openapi.json`
- Modify: `frontend/src/shared/lib/api.schema.d.ts`

**Interfaces:**
- Consumes: backend schemas with `period_markers`
- Produces: `ApiNbaKalshiPrediction["period_markers"]` and the WNBA, NFL, MLB equivalents

- [ ] **Step 1: Export the schema**

Run: `cd /Users/alexgonzalez/Documents/statvista && PYTHONPATH=backend backend/.venv/bin/python scripts/export_openapi.py`

Run: `cd frontend && npm run generate:api`

- [ ] **Step 2: Confirm the generated types**

Expected: `frontend/src/shared/lib/api.schema.d.ts` includes `period_markers` on `NbaKalshiPrediction`, `WnbaKalshiPrediction`, `NflKalshiPrediction`, and `MlbKalshiPrediction`.

- [ ] **Step 3: Commit**

```bash
git add frontend/openapi.json frontend/src/shared/lib/api.schema.d.ts
git commit -m "chore: export Kalshi period marker types"
```

Skip this commit unless the user asks.

---

### Task 7: NBA Predictions chart live mode and polling

**Files:**
- Modify: `frontend/src/features/basketball/hooks/useNbaKalshiPrediction.ts`
- Modify: `frontend/src/features/basketball/hooks/useNbaKalshiPrediction.test.tsx`
- Modify: `frontend/src/features/basketball/game/NbaKalshiPrediction.tsx`
- Modify: `frontend/src/features/basketball/game/NbaKalshiPrediction.test.tsx`

**Interfaces:**
- Consumes: `ApiNbaKalshiPrediction.period_markers`
- Produces: `useNbaKalshiPrediction({ espnEventId, kickoff, status, enabled })`
- Produces: live NBA Predictions chart labeled by `period_markers`

- [ ] **Step 1: Write the failing hook and chart tests**

In `useNbaKalshiPrediction.test.tsx` add:

```tsx
it("keeps polling after kickoff while the game is live", async () => {
  vi.useFakeTimers();
  renderHook(() =>
    useNbaKalshiPrediction({
      espnEventId: "401910179",
      kickoff: "2026-12-24T00:30:00Z",
      status: "live",
    }),
  );
  await flushPromises();
  expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(1);
  await act(async () => {
    await vi.advanceTimersByTimeAsync(60_000);
  });
  expect(fetchNbaKalshiPrediction.mock.calls.length).toBeGreaterThan(1);
});

it("does not poll a final game", async () => {
  vi.useFakeTimers();
  renderHook(() =>
    useNbaKalshiPrediction({
      espnEventId: "401910179",
      kickoff: "2026-12-24T00:30:00Z",
      status: "final",
    }),
  );
  await flushPromises();
  const calls = fetchNbaKalshiPrediction.mock.calls.length;
  await act(async () => {
    await vi.advanceTimersByTimeAsync(180_000);
  });
  expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(calls);
});
```

Keep the existing test that preview polling stops at kickoff, passing `status: "scheduled"`.

In `NbaKalshiPrediction.test.tsx` add:

```tsx
it("labels a live Q2 chart with Q1 and Q2 only", async () => {
  const start = 1_766_000_000;
  fetchNbaKalshiPrediction.mockResolvedValue(
    predictionPayload({
      timeline: [
        { ts: start, away_win_pct: 55, home_win_pct: 46 },
        { ts: start + 1800, away_win_pct: 61, home_win_pct: 40 },
      ],
      period_markers: [
        { label: "Q1", start_ts: start },
        { label: "Q2", start_ts: start + 1500 },
      ],
    }),
  );
  renderWithClient(
    <NbaKalshiPrediction detail={{ ...scheduledDetail(), status: "live", statusLabel: "Q2 6:12" }} />,
  );
  expect(await screen.findByText("Q1")).toBeInTheDocument();
  expect(screen.getByText("Q2")).toBeInTheDocument();
  expect(screen.queryByText("Q3")).not.toBeInTheDocument();
  expect(screen.queryByText("Dec 22")).not.toBeInTheDocument();
});
```

Add `period_markers: []` to `predictionPayload()` so preview tests still type-check.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/features/basketball/hooks/useNbaKalshiPrediction.test.tsx src/features/basketball/game/NbaKalshiPrediction.test.tsx`

Expected: FAIL because live polling stops at kickoff and the chart still draws date labels

- [ ] **Step 3: Write minimal implementation**

Update `useNbaKalshiPrediction`:

```ts
export function useNbaKalshiPrediction({
  espnEventId,
  kickoff,
  status = "scheduled",
  enabled = true,
}: {
  espnEventId: string;
  kickoff: string | null | undefined;
  status?: "scheduled" | "live" | "halftime" | "final";
  enabled?: boolean;
}) {
  // existing visibility + kickoff timer
  const live = status === "live" || status === "halftime";
  return useQuery({
    queryKey: ["nba", "kalshi-prediction", espnEventId, status],
    queryFn: () => fetchNbaKalshiPrediction(espnEventId),
    enabled: Boolean(espnEventId) && enabled,
    refetchInterval: () => {
      if (!enabled || !visible) return false;
      if (live) return REFETCH_MS;
      if (status === "scheduled" && beforeKickoff(kickoff, Date.now())) return REFETCH_MS;
      return false;
    },
    refetchIntervalInBackground: false,
  });
}
```

In `NbaKalshiPrediction.tsx`:

- Pass `status: detail.status` into the hook.
- `const liveChart = detail.status !== "scheduled";`
- `const timeline = liveChart ? (prediction?.timeline ?? []) : lastThreeDays(prediction?.timeline ?? []);`
- Replace `dateLabels(...)` with marker labels when `liveChart`:

```ts
function periodLabels(
  markers: Array<{ label: string; start_ts: number }>,
  minTs: number,
  maxTs: number,
): Array<{ key: string; x: number; label: string }> {
  return markers
    .filter((marker) => marker.start_ts >= minTs && marker.start_ts <= maxTs)
    .map((marker) => ({
      key: marker.label,
      x: xForTs(marker.start_ts, minTs, maxTs),
      label: marker.label,
    }));
}
```

Keep preview date labels when `detail.status === "scheduled"`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/features/basketball/hooks/useNbaKalshiPrediction.test.tsx src/features/basketball/game/NbaKalshiPrediction.test.tsx src/features/basketball/game/NbaPregameCenter.test.tsx`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/features/basketball/hooks/useNbaKalshiPrediction.ts frontend/src/features/basketball/hooks/useNbaKalshiPrediction.test.tsx frontend/src/features/basketball/game/NbaKalshiPrediction.tsx frontend/src/features/basketball/game/NbaKalshiPrediction.test.tsx
git commit -m "feat: draw NBA live Kalshi predictions by quarter"
```

Skip this commit unless the user asks.

---

### Task 8: Put NBA Predictions on live and final Summary

**Files:**
- Modify: `frontend/src/features/basketball/game/NbaInGameCenter.tsx`
- Modify: `frontend/src/features/basketball/game/NbaLiveCenter.test.tsx`

**Interfaces:**
- Consumes: `NbaKalshiPrediction`
- Produces: live/final Summary side rail with `nba-kalshi-prediction` in the old `wnba-game-flow` slot

- [ ] **Step 1: Write the failing test**

In `NbaLiveCenter.test.tsx`, mock `fetchNbaKalshiPrediction` the same way `NbaPregameCenter.test.tsx` does, returning a live payload with `period_markers`. Change the layout test:

```tsx
const winProb = within(side).getByTestId("nba-kalshi-prediction");
...
expect(within(side).queryByTestId("wnba-game-flow")).not.toBeInTheDocument();
expect(within(side).getByRole("heading", { name: "Predictions" })).toBeInTheDocument();
```

Keep the order assertions: quarter card, then Predictions, then line tracker.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/features/basketball/game/NbaLiveCenter.test.tsx`

Expected: FAIL because Summary still renders `wnba-game-flow`

- [ ] **Step 3: Write minimal implementation**

In `NbaInGameCenter.tsx` replace:

```tsx
import { WinProbabilityPanel } from "./WinProbabilityPanel";
```

with:

```tsx
import { NbaKalshiPrediction } from "./NbaKalshiPrediction";
```

and replace `<WinProbabilityPanel detail={detail} />` with `<NbaKalshiPrediction detail={detail} />`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/features/basketball/game/NbaLiveCenter.test.tsx src/pages/GameDetailPage.test.tsx`

Expected: PASS. Preview still shows Predictions.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/features/basketball/game/NbaInGameCenter.tsx frontend/src/features/basketball/game/NbaLiveCenter.test.tsx
git commit -m "feat: show NBA live Predictions instead of ESPN win probability"
```

Skip this commit unless the user asks.

---

### Task 9: WNBA live Predictions chart and Summary slot

**Files:**
- Modify: `frontend/src/features/basketball/hooks/useWnbaKalshiPrediction.ts`
- Modify: `frontend/src/features/basketball/game/WnbaKalshiPrediction.tsx`
- Modify: `frontend/src/features/basketball/game/WnbaKalshiPrediction.test.tsx`
- Modify: `frontend/src/features/basketball/game/WnbaInGameCenter.tsx`
- Modify: `frontend/src/features/basketball/game/WnbaLiveCenter.test.tsx`
- Modify: `frontend/src/app/AppRouter.test.tsx`

**Interfaces:**
- Produces: `useWnbaKalshiPrediction({ espnEventId, kickoff, status, enabled })`
- Produces: WNBA live/final Summary `wnba-kalshi-prediction`

- [ ] **Step 1: Write the failing tests**

Add the same live Q2 label test used for NBA to `WnbaKalshiPrediction.test.tsx`. Assert `Q1` and `Q2` are visible and `Q3` is not. Existing WNBA Predictions tests already cover keeping the last good chart after a failed poll.

In `WnbaLiveCenter.test.tsx` replace `wnba-game-flow` with `wnba-kalshi-prediction` and mock `fetchWnbaKalshiPrediction`.

In `AppRouter.test.tsx`, change `"renders win probability beneath shot chart and play-by-play"` so the live WNBA page expects **Predictions** instead of **Win probability**. Mock `/kalshi-prediction` in that fetch handler:

```ts
if (String(url).includes("/kalshi-prediction")) {
  return {
    ok: true,
    json: async () => ({
      espn_event_id: "401857098",
      source_label: "Kalshi",
      kickoff: "2026-07-29T23:00:00Z",
      as_of: "2026-07-29T23:40:00Z",
      away_win_pct: 46,
      home_win_pct: 54,
      timeline: [
        { ts: 1753827600, away_win_pct: 48, home_win_pct: 52 },
        { ts: 1753829400, away_win_pct: 46, home_win_pct: 54 },
      ],
      period_markers: [{ label: "Q1", start_ts: 1753827600 }],
      unavailable_reason: null,
    }),
  };
}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/features/basketball/game/WnbaKalshiPrediction.test.tsx src/features/basketball/game/WnbaLiveCenter.test.tsx src/app/AppRouter.test.tsx`

Expected: FAIL on missing Q1/Q2 labels or still finding Win probability

- [ ] **Step 3: Write minimal implementation**

Apply the NBA Task 7 hook and chart changes to the WNBA hook and `WnbaKalshiPrediction.tsx`. Query key: `["wnba", "kalshi-prediction", espnEventId, status]`. In `WnbaInGameCenter.tsx` replace `WinProbabilityPanel` with `WnbaKalshiPrediction`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/features/basketball/game/WnbaKalshiPrediction.test.tsx src/features/basketball/game/WnbaLiveCenter.test.tsx src/features/basketball/game/WnbaPregameCenter.test.tsx src/app/AppRouter.test.tsx`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/features/basketball/hooks/useWnbaKalshiPrediction.ts frontend/src/features/basketball/game/WnbaKalshiPrediction.tsx frontend/src/features/basketball/game/WnbaKalshiPrediction.test.tsx frontend/src/features/basketball/game/WnbaInGameCenter.tsx frontend/src/features/basketball/game/WnbaLiveCenter.test.tsx frontend/src/app/AppRouter.test.tsx
git commit -m "feat: show WNBA live Kalshi Predictions by quarter"
```

Skip this commit unless the user asks.

---

### Task 10: NFL live Predictions chart and Summary slot

**Files:**
- Modify: `frontend/src/features/nfl/hooks/useNflKalshiPrediction.ts`
- Modify: `frontend/src/features/nfl/hooks/useNflKalshiPrediction.test.tsx`
- Modify: `frontend/src/features/nfl/game/NflKalshiPrediction.tsx`
- Modify: `frontend/src/features/nfl/game/NflKalshiPrediction.test.tsx`
- Modify: `frontend/src/features/nfl/game/NflLiveCenter.tsx`
- Modify: `frontend/src/features/nfl/game/NflLiveCenter.test.tsx`

**Interfaces:**
- Produces: `useNflKalshiPrediction({ espnEventId, kickoff, status, enabled })`
- Produces: NFL live/final Summary Predictions board. `NflFinalCenter` already reuses `NflLiveCenter`.

- [ ] **Step 1: Write the failing tests**

Add live polling and Q2 label tests to the NFL hook and chart tests, matching Task 7. In `NflLiveCenter.test.tsx` replace `wnba-game-flow` with `nfl-kalshi-prediction`. Mock `fetchNflKalshiPrediction`. Existing `NflKalshiPrediction` tests already cover keeping the last good chart after a failed poll.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/features/nfl/hooks/useNflKalshiPrediction.test.tsx src/features/nfl/game/NflKalshiPrediction.test.tsx src/features/nfl/game/NflLiveCenter.test.tsx`

Expected: FAIL because live Summary still uses `WinProbabilityPanel`

- [ ] **Step 3: Write minimal implementation**

Apply Task 7 hook/chart behavior to NFL. In `NflLiveCenter.tsx` replace:

```tsx
{detail.winProbability?.timeline.length ? (
  <WinProbabilityPanel detail={detail} />
) : null}
```

with:

```tsx
<NflKalshiPrediction detail={detail} />
```

Always show the Predictions box, including the unavailable state.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/features/nfl/game/NflKalshiPrediction.test.tsx src/features/nfl/game/NflLiveCenter.test.tsx src/features/nfl/game/NflFinalCenter.test.tsx src/features/nfl/game/NflPregameCenter.test.tsx src/pages/NflGameDetailPage.test.tsx`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/features/nfl/hooks/useNflKalshiPrediction.ts frontend/src/features/nfl/hooks/useNflKalshiPrediction.test.tsx frontend/src/features/nfl/game/NflKalshiPrediction.tsx frontend/src/features/nfl/game/NflKalshiPrediction.test.tsx frontend/src/features/nfl/game/NflLiveCenter.tsx frontend/src/features/nfl/game/NflLiveCenter.test.tsx
git commit -m "feat: show NFL live Kalshi Predictions by quarter"
```

Skip this commit unless the user asks.

---

### Task 11: MLB live Predictions chart and Summary slot

**Files:**
- Modify: `frontend/src/features/mlb/hooks/useMlbKalshiPrediction.ts`
- Modify: `frontend/src/features/mlb/game/MlbKalshiPrediction.tsx`
- Modify: `frontend/src/features/mlb/game/MlbLiveCenter.tsx`
- Modify: `frontend/src/features/mlb/game/MlbFinalCenter.tsx`
- Modify: `frontend/src/features/mlb/game/MlbLiveCenter.test.tsx`
- Modify: `frontend/src/features/mlb/game/MlbFinalCenter.test.tsx`
- Modify: `frontend/src/features/mlb/game/MlbPregameCenter.test.tsx` only if the prediction payload fixture needs `period_markers: []`

**Interfaces:**
- Produces: `useMlbKalshiPrediction({ mlbGamePk, kickoff, status, enabled })`
- Produces: MLB live/final Summary Predictions board with inning labels `1`, `2`, `3`

- [ ] **Step 1: Write the failing tests**

Add an MLB chart test that a live second-inning game shows `1` and `2` and does not show `3`. Update live and final center tests to expect the MLB Predictions test id and **Predictions**, and to assert `MlbWinProbability` / Game flow is gone. Mock `fetchMlbKalshiPrediction`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/features/mlb/game/MlbLiveCenter.test.tsx src/features/mlb/game/MlbFinalCenter.test.tsx`

Expected: FAIL because live/final still render `MlbWinProbability`

- [ ] **Step 3: Write minimal implementation**

Apply Task 7 polling and live-axis behavior to the MLB hook and `MlbKalshiPrediction.tsx`. MLB `kickoff` is `detail.startTime`. Query key: `["mlb", "kalshi-prediction", mlbGamePk, status]`. Replace `<MlbWinProbability detail={detail} compact />` in `MlbLiveCenter.tsx` and `MlbFinalCenter.tsx` with `<MlbKalshiPrediction detail={detail} />`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/features/mlb/game/MlbLiveCenter.test.tsx src/features/mlb/game/MlbFinalCenter.test.tsx src/features/mlb/game/MlbPregameCenter.test.tsx src/features/mlb/game/MlbProjectedLineups.test.tsx`

Expected: PASS. Preview still shows the 3-day Predictions chart.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/features/mlb/hooks/useMlbKalshiPrediction.ts frontend/src/features/mlb/game/MlbKalshiPrediction.tsx frontend/src/features/mlb/game/MlbLiveCenter.tsx frontend/src/features/mlb/game/MlbFinalCenter.tsx frontend/src/features/mlb/game/MlbLiveCenter.test.tsx frontend/src/features/mlb/game/MlbFinalCenter.test.tsx
git commit -m "feat: show MLB live Kalshi Predictions by inning"
```

Skip this commit unless the user asks.

---

### Task 12: Verify live Predictions in the browser

**Files:**
- None, unless a verification failure requires a fix in the files above

- [ ] **Step 1: Start API and frontend if they are not already running**

API: `cd backend && set -a && source ../.env && set +a && PYTHONPATH=..:. .venv/bin/uvicorn app.main:app --reload --port 8000`

Site: `cd frontend && npm run dev`

Local compose site, if already up: `http://127.0.0.1:8080/nba/matchups`

- [ ] **Step 2: Check preview is unchanged**

Open a scheduled NBA game preview. Confirm **Predictions** still uses date labels and **Lines as of**. Confirm the 3-day chart is still there.

- [ ] **Step 3: Check live and final Summary**

Open a live or final NBA, WNBA, NFL, and MLB game if one is on the slate. Confirm Summary shows **Predictions** in the old win-probability slot, with Kalshi percents and quarter or inning labels. Confirm ESPN **Win probability** / **Game flow** is gone. If Kalshi has no series, confirm `Predictions unavailable`. Confirm Boxscore still loads.

If no live game is available, use a final game from the current slate.

- [ ] **Step 4: Run the focused suites once more**

Run: `backend/.venv/bin/pytest backend/tests/test_nba_kalshi_prediction.py backend/tests/test_wnba_kalshi_prediction.py backend/tests/test_nfl_kalshi_prediction.py backend/tests/test_mlb_kalshi_prediction.py -v`

Run: `cd frontend && npx vitest run src/features/basketball src/features/nfl src/features/mlb src/app/AppRouter.test.tsx src/pages/GameDetailPage.test.tsx src/pages/NflGameDetailPage.test.tsx`

Expected: PASS
