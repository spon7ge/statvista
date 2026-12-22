# NFL Live Game Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a live NFL game page at `/nfl/games/:espnEventId` with the NBA live shell, ESPN field graphic, Scoring Plays / All Drives, side cards, and a Passing/Rushing/Receiving Boxscore.

**Architecture:** Backend reads ESPN NFL summary into an NFL-specific payload. Live and halftime matchup cards link to the new page. Frontend NFL components own the field, drive feed, football box score, and top performers. Shared chrome stays shared: tabs, win-probability chart, game info layout.

**Tech Stack:** FastAPI, Pydantic, pytest, React, React Query, Vitest.

## Global Constraints

- Route is `/nfl/games/:espnEventId`.
- Live and halftime NFL matchup cards link to that route. Scheduled and final cards stay unlinkable.
- If a live game goes final while the page is open, the page keeps showing the same Summary and Boxscore.
- A direct visit to a scheduled or final game id still renders if ESPN returns the game.
- Header matches NBA. Status labels reuse the NFL scoreboard labels, for example `Q3 7:40` or `Halftime`.
- Tabs match NBA live and final: Summary and Boxscore. Summary is the default. `?tab=boxscore` opens Boxscore.
- Data comes from ESPN NFL summary.
- The API payload is NFL-specific. Basketball `GameDetail` types stay unchanged.
- The page polls every 18 seconds while status is `live` or `halftime`.
- Back link goes to `/nfl/matchups`.
- Invalid ids return 404 `Game not found`. ESPN failure returns 502 `NFL game is temporarily unavailable`.
- Tests first. Do not commit unless the user asks.

## File map

- Create: `backend/app/domains/nfl/schemas_game_detail.py`
- Create: `backend/app/domains/nfl/game_detail.py`
- Create: `backend/tests/fixtures/espn_nfl_summary.json`
- Create: `backend/tests/test_nfl_game_detail_normalize.py`
- Create: `backend/tests/test_nfl_game_detail_route.py`
- Modify: `backend/app/domains/nfl/routes.py`
- Modify: `backend/app/openapi_export.py`
- Modify: `backend/tests/test_api_router.py`
- Modify: `frontend/openapi.json`, `frontend/src/shared/lib/api.schema.d.ts`
- Modify: `frontend/src/shared/lib/api.ts`
- Modify: `frontend/src/shared/lib/gameDetailHref.ts` and `gameDetailHref.test.ts`
- Modify: `frontend/src/features/basketball/league/MatchupGameCard.test.tsx`
- Modify: `frontend/src/pages/LeagueMatchupsPage.test.tsx`
- Modify: `frontend/src/app/AppRouter.tsx` and `AppRouter.test.tsx`
- Modify: `frontend/src/features/basketball/game/WinProbabilityPanel.tsx` — accept a shared chart input, not only basketball `GameDetail`
- Create: `frontend/src/features/nfl/game/*` — types, mapper, header, field, feed, side cards, boxscore, live center
- Create: `frontend/src/features/nfl/hooks/useNflGameDetail.ts`
- Create: `frontend/src/pages/NflGameDetailPage.tsx` and test

---

### Task 1: Normalize ESPN NFL summary

**Files:**
- Create: `backend/tests/fixtures/espn_nfl_summary.json`
- Create: `backend/tests/test_nfl_game_detail_normalize.py`
- Create: `backend/app/domains/nfl/schemas_game_detail.py`
- Create: `backend/app/domains/nfl/game_detail.py`

**Interfaces:**
- Produces: `normalize_espn_summary(payload, espn_event_id, fetched_at) -> NflGameDetail`
- Produces: `is_valid_espn_event_id(espn_event_id: str) -> bool`
- Situation comes from the latest drive play `end` block. Kickoff, punt, or missing down yields `situation: null`, with `last_play_text` still available on the detail when a play exists.

- [ ] Write failing normalize tests for teams, status label `Q3 7:40`, situation, scoring plays, drives, line score, win probability, box score groups, team stats, and missing situation.
- [ ] Run `backend/.venv/bin/pytest backend/tests/test_nfl_game_detail_normalize.py -v` and confirm failure.
- [ ] Implement schemas and normalizer.
- [ ] Re-run the normalize tests and confirm they pass.

### Task 2: NFL game detail route

**Files:**
- Create: `backend/tests/test_nfl_game_detail_route.py`
- Modify: `backend/app/domains/nfl/routes.py`
- Modify: `backend/app/openapi_export.py`
- Modify: `backend/tests/test_api_router.py`

**Interfaces:**
- Produces: `GET /api/nfl/games/{espn_event_id}` returning `NflGameDetail`
- Cache: live/halftime 15s, otherwise 60s, not-found 45s

- [ ] Write failing route tests for 200 live payload, 404 invalid/unknown id, and 502 ESPN failure.
- [ ] Run the route tests and confirm failure.
- [ ] Implement fetch, cache, and route.
- [ ] Re-run route, router, and normalize tests.

### Task 3: Link live NFL cards

**Files:**
- Modify: `frontend/src/shared/lib/gameDetailHref.ts`
- Modify: `frontend/src/shared/lib/gameDetailHref.test.ts`
- Modify: `frontend/src/features/basketball/league/MatchupGameCard.test.tsx`
- Modify: `frontend/src/pages/LeagueMatchupsPage.test.tsx`

**Interfaces:**
- `gameDetailHref` accepts `status` and returns `/nfl/games/:id` only for NFL `live` and `halftime`.

- [ ] Write failing href and card-link tests.
- [ ] Run those tests and confirm failure.
- [ ] Implement href and pass `status` from the matchup card.
- [ ] Re-run the href, card, and NFL matchups tests.

### Task 4: NFL game page shell

**Files:**
- Create: frontend NFL types, mapper, hook, header, live center, page
- Modify: `frontend/src/shared/lib/api.ts`
- Modify: `frontend/src/app/AppRouter.tsx` and `AppRouter.test.tsx`
- Modify: OpenAPI generated files after exporting schema

**Interfaces:**
- `fetchNflGameDetail(espnEventId)` -> NFL payload
- `useNflGameDetail` polls every 18s while live or halftime
- Page route `/nfl/games/:espnEventId`

- [ ] Export OpenAPI and regenerate frontend schema.
- [ ] Write failing page tests for header, Summary/Boxscore tabs, loading, and unable-to-load.
- [ ] Implement fetch helper, hook, header, live center, page, and route.
- [ ] Re-run page and router tests.

### Task 5: Summary field, feed, and side cards

**Files:**
- Create: `NflField`, `NflPlayFeed`, `NflQuarterScoreCard`, `NflTopPerformers`, `NflTeamStatsCard`, `NflGameInfo`
- Modify: `WinProbabilityPanel` to accept the shared chart input
- Modify: NFL live center to compose Summary

- [ ] Write failing tests for field orientation and missing-situation markers, Scoring Plays default, All Drives cards, top performers, and team stats.
- [ ] Implement the Summary pieces.
- [ ] Re-run the Summary tests.

### Task 6: Boxscore tab

**Files:**
- Create: `frontend/src/features/nfl/game/NflBoxScore.tsx` and test
- Modify: NFL live center to render Boxscore

- [ ] Write failing tests for team toggle and Passing/Rushing/Receiving tables.
- [ ] Implement `NflBoxScore`.
- [ ] Re-run boxscore and live-center tests.

### Task 7: Verify

- [ ] Run backend NFL game-detail tests.
- [ ] Run frontend NFL game, href, matchup, and router tests.
- [ ] Open a live NFL game in the browser and confirm Summary and Boxscore.
