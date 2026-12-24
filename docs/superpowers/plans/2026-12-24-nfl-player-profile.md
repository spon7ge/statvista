# NFL Player Profile Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an NFL player profile page that follows the NBA profile, with position-aware stats and name links from NFL game pages and the props board.

**Architecture:** `GET /api/nfl/players/{player_slug}/profile` resolves a slug from nflverse names and a 32-team ESPN roster index. Season, last five, and splits come from the weekly nflverse cache. Bio, headshot, and career come from ESPN. The React page copies the NBA profile chrome and links NFL names to `/nfl/players/:playerSlug`.

**Tech Stack:** FastAPI, Pydantic, Polars, pytest, React, React Query, Vitest.

## Global Constraints

- Route is `/nfl/players/:playerSlug`. API is `GET /api/nfl/players/{player_slug}/profile`.
- NBA, WNBA, and MLB pages stay unchanged.
- Slugs use the NBA rule: `Ja'Marr Chase` → `jamarr-chase`. A slug is built from a name, never the other way around.
- Exact slug wins. Name variants match only when they point at one player. Ambiguous slug is a miss.
- Join nflverse `player_id` to ESPN through cached roster `espn_id` → `gsis_id`.
- Pages read the weekly nflverse cache and do not download nflverse.
- Career averages come from ESPN career totals, not from averaging season averages.
- Alias list: `JAC`→`JAX`, `WAS`→`WSH`, `LA`→`LAR`.
- Days Rest splits are omitted.
- Unknown slug: 404 `Player not found`. ESPN down with no cache match: 502 `Player is temporarily unavailable`. Missing weekly cache is not a 502 by itself.
- Successful profile: `Cache-Control: private, max-age=300`.
- Tests first. Do not commit unless the user asks.
- Spec: `docs/superpowers/specs/2026-12-24-nfl-player-profile-design.md`.

## File map

- Modify: `backend/app/domains/nfl/schemas_game_detail.py` — add `name` on `NflGameLeaderCard`
- Modify: `backend/app/domains/nfl/game_detail.py` — fill leader `name`
- Modify: `backend/app/domains/nfl/schemas_team_preview.py` — add `name` on `NflTeamLeaderCard`
- Modify: `backend/app/domains/nfl/team_preview.py` — fill leader `name`
- Modify: `backend/tests/test_nfl_scheduled_preview.py`, `backend/tests/test_nfl_team_preview.py`, `backend/tests/test_nfl_game_detail_normalize.py`
- Modify: `frontend/src/features/nfl/game/types.ts`, `mapNflGameDetail.ts`, `testFixtures.ts`, `NflTeamPreview.tsx`, `selectNflTopPerformers.ts`
- Modify: `backend/app/providers/espn/nfl_roster.py` — league-wide player index
- Create: `backend/app/domains/nfl/player_slug.py`
- Create: `backend/tests/test_nfl_player_slug.py`
- Create: `backend/app/domains/nfl/player_stats.py` — position group, played games, averages, game lines
- Create: `backend/app/domains/nfl/player_splits.py`
- Create: `backend/app/domains/nfl/schemas_player_profile.py`
- Create: `backend/app/domains/nfl/player_profile.py`
- Create: `backend/tests/test_nfl_player_profile.py`
- Modify: `backend/app/domains/nfl/routes.py`
- Modify: `backend/app/openapi_export.py`
- Modify: `frontend/openapi.json`, `frontend/src/shared/lib/api.schema.d.ts`, `frontend/src/shared/lib/api.ts`
- Create: `frontend/src/features/nfl/playerSlug.ts` and test
- Create: `frontend/src/features/nfl/hooks/useNflPlayerProfile.ts`
- Create: `frontend/src/features/nfl/player/nflPlayerStats.ts` and test
- Create: `frontend/src/features/nfl/player/nflPlayerProps.ts` and test
- Create: `frontend/src/features/nfl/player/openPlayer.tsx` and test
- Create: `frontend/src/pages/NflPlayerProfilePage.tsx` and test
- Modify: `frontend/src/app/AppRouter.tsx`
- Modify: NFL game surfaces and `NflPropPicksPage.tsx` / `NbaPropPicksTable.tsx` so NFL names link

Reuse `canonical_nfl_abbrev` from `backend/app/domains/nfl/kalshi_prediction.py` for team matching. Reuse NBA slug helpers from `backend/app/domains/nba/player_slug.py` (`player_slug`, `resolve_player_key`) rather than copying the algorithm. Reuse passer-rating math from `backend/app/domains/nfl/team_preview.py`.

---

### Task 1: Add full names to NFL leader cards

**Files:**
- Modify: `backend/app/domains/nfl/schemas_game_detail.py`
- Modify: `backend/app/domains/nfl/game_detail.py`
- Modify: `backend/app/domains/nfl/schemas_team_preview.py`
- Modify: `backend/app/domains/nfl/team_preview.py`
- Modify: `backend/tests/test_nfl_scheduled_preview.py`
- Modify: `frontend/src/features/nfl/game/types.ts`
- Modify: `frontend/src/features/nfl/game/mapNflGameDetail.ts`
- Modify: `frontend/src/features/nfl/game/testFixtures.ts`
- Modify: `frontend/src/features/nfl/game/NflTeamPreview.tsx`
- Modify: `frontend/src/features/nfl/game/selectNflTopPerformers.ts`
- Modify: matching frontend tests and fixtures that construct leader cards

**Interfaces:**
- Produces: `NflGameLeaderCard.name: str`, `NflTeamLeaderCard.name: str`
- Produces: frontend `NflGameLeaderCard.name: string`, team-preview leader `name: string`, top-performer `name: string`

- [ ] **Step 1: Write the failing backend assertions**

In `backend/tests/test_nfl_scheduled_preview.py`, extend the existing leader assertions:

```python
assert passing.last_name == "Stroud"
assert passing.name == "C.J. Stroud"
```

In `backend/tests/test_nfl_team_preview.py`, assert the passing leader `name` is the roster display name. In `backend/tests/test_nfl_game_detail_normalize.py`, assert a game-leader card includes `name`.

- [ ] **Step 2: Run test to verify it fails**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_scheduled_preview.py -v`

Expected: FAIL because `name` is missing.

- [ ] **Step 3: Add `name` to the payloads**

On both leader card models:

```python
name: str
last_name: str
```

In `game_detail.py` when building `NflGameLeaderCard`, set `name=name` from `athlete.displayName`.

In `team_preview.py` when building `NflTeamLeaderCard`, set `name=athlete.name`.

Keep showing `last_name` on the cards. Do not change the visible last-name UI in this task.

- [ ] **Step 4: Map `name` on the frontend types**

Add `name: string` beside `lastName` on game leaders, team-preview leaders, and top performers. Top performers already have `leader.athlete.name`; store that as `name`. Update fixtures so TypeScript compiles.

- [ ] **Step 5: Run backend and frontend tests**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_scheduled_preview.py backend/tests/test_nfl_team_preview.py backend/tests/test_nfl_game_detail_normalize.py -v`

Run: `cd frontend && npx vitest run src/features/nfl`

Expected: PASS

- [ ] **Step 6: Commit only if the user asks**

---

### Task 2: NFL slug lookup and ESPN roster index

**Files:**
- Modify: `backend/app/providers/espn/nfl_roster.py`
- Create: `backend/app/domains/nfl/player_slug.py`
- Create: `backend/tests/test_nfl_player_slug.py`
- Create: `frontend/src/features/nfl/playerSlug.ts`
- Create: `frontend/src/features/nfl/playerSlug.test.ts`

**Interfaces:**
- Produces: `get_nfl_player_index() -> dict[str, NflRosterPlayer]`
- Produces: `NflRosterPlayer` with `espn_id`, `position`, `team_abbrev`, `headshot_url`, `name`
- Produces: `resolve_nfl_player_key(slug: str) -> tuple[str | None, dict, bool]`
- Produces: frontend `playerSlug(name: string) -> string`

- [ ] **Step 1: Write the failing slug tests**

`backend/tests/test_nfl_player_slug.py`:

```python
from app.domains.nba.player_slug import player_slug, resolve_player_key

def test_nfl_slug_keeps_suffixes_and_apostrophes() -> None:
    assert player_slug("Ja'Marr Chase") == "jamarr-chase"
    assert player_slug("Amon-Ra St. Brown") == "amon-ra-st-brown"
    assert player_slug("Kenneth Walker III") == "kenneth-walker-iii"

def test_ambiguous_variant_is_no_match() -> None:
    names = ["Josh Allen", "Josh Allen Jr."]
    assert resolve_player_key("josh-allen", names) is None
```

`frontend/src/features/nfl/playerSlug.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { playerSlug } from "./playerSlug";

it("slugs Ja'Marr Chase", () => {
  expect(playerSlug("Ja'Marr Chase")).toBe("jamarr-chase");
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_slug.py -v`

Run: `cd frontend && npx vitest run src/features/nfl/playerSlug.test.ts`

Expected: frontend FAIL because `playerSlug.ts` is missing. Backend slug cases can pass immediately if they import the NBA helpers; keep them as the contract.

- [ ] **Step 3: Build the ESPN NFL index and slug resolver**

In `nfl_roster.py`, add a league index modeled on `get_nba_player_index`:

- Teams URL: `https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/teams`
- Roster URL: existing `ESPN_ROSTER_URL`
- Index key: normalized display name
- Value: espn id, position, team abbrev, headshot, display name
- Cache the league index for 900 seconds
- Headshot: `https://a.espncdn.com/i/headshots/nfl/players/full/{espn_id}.png`

`player_slug.py`:

```python
from app.domains.nba.player_slug import player_slug, resolve_player_key
from app.domains.betting.nfl_log_cache import load_nfl_table
from app.providers.espn.nfl_roster import get_nfl_player_index

async def nfl_slug_names() -> tuple[list[str], dict, bool]:
    names: list[str] = []
    try:
        frame = load_nfl_table("player_week")
        for row in frame.iter_rows(named=True):
            name = str(row.get("player_display_name") or "").strip()
            if name:
                names.append(name)
    except Exception:
        pass
    espn_ok = True
    try:
        index = await get_nfl_player_index()
    except Exception:
        index = {}
        espn_ok = False
    if not index:
        espn_ok = False
    for entry in index.values():
        names.append(str(entry.get("name") or ""))
    return names, index, espn_ok

async def resolve_nfl_player_key(slug: str) -> tuple[str | None, dict, bool]:
    names, index, espn_ok = await nfl_slug_names()
    return resolve_player_key(slug, names), index, espn_ok
```

Frontend `playerSlug.ts` copies `frontend/src/features/nba/playerSlug.ts`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_slug.py -v`

Run: `cd frontend && npx vitest run src/features/nfl/playerSlug.test.ts`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

---

### Task 3: Position groups and stat lines from nflverse rows

**Files:**
- Create: `backend/app/domains/nfl/player_stats.py`
- Create: `backend/tests/test_nfl_player_stats.py`

**Interfaces:**
- Produces: `position_group(position: str | None) -> str` returning `qb|rb|wr|te|def|k|p|ret|other`
- Produces: `played(row: dict) -> bool`
- Produces: `season_line(group: str, rows: list[dict], label: str) -> dict | None`
- Produces: `game_line(group: str, row: dict) -> dict`
- Consumes: nflverse week/reg row field names already used by props and team preview (`passing_yards`, `completions`, `attempts`, `passing_tds`, `passing_interceptions`, `carries`, `rushing_yards`, `rushing_tds`, `receptions`, `targets`, `receiving_yards`, `receiving_tds`, `def_tackles_solo`, `def_tackle_assists`, `def_sacks`, `def_tackles_for_loss`, `def_pass_defended`, `def_interceptions`, `fg_made`, `fg_att`, `fg_long`, `pat_made`, `pat_att`)

- [ ] **Step 1: Write the failing tests**

```python
from app.domains.nfl.player_stats import game_line, played, position_group, season_line

def test_position_group_table() -> None:
    assert position_group("QB") == "qb"
    assert position_group("WR") == "wr"
    assert position_group("CB") == "def"
    assert position_group("K") == "k"
    assert position_group("P") == "p"

def test_played_includes_punts() -> None:
    assert played({"attempts": 0, "punt_attempts": 4}) is True
    assert played({"attempts": 0, "carries": 0, "targets": 0}) is False

def test_qb_season_line_adds_rushing_only_when_attempts_exist() -> None:
    pocket = season_line("qb", [{"attempts": 30, "completions": 20, "passing_yards": 250, "passing_tds": 2, "passing_interceptions": 0, "carries": 0, "rushing_yards": 0, "rushing_tds": 0}], "2026")
    dual = season_line("qb", [{"attempts": 30, "completions": 20, "passing_yards": 250, "passing_tds": 2, "passing_interceptions": 0, "carries": 6, "rushing_yards": 40, "rushing_tds": 1}], "2026")
    assert pocket["rush_att"] is None
    assert dual["rush_att"] == 6
    assert dual["pass_yds"] == 250
```

- [ ] **Step 2: Run test to verify it fails**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_stats.py -v`

Expected: FAIL with import error.

- [ ] **Step 3: Implement position stats**

`played` is true when any of these is > 0: `attempts`, `carries`, `targets`, `def_tackles_solo`, `def_tackle_assists`, `def_sacks`, `fg_att`, `pat_att`, `punt_attempts`, `punt_returns`, `kickoff_returns`.

Season lines sum counting stats and compute:

- QB `cmp_pct = completions / attempts * 100`, `rtg` with the team-preview passer rating formula
- RB/WR `avg = yards / attempts or receptions`
- K `fg_pct = fg_made / fg_att * 100`, `pts = fg_made * 3 + pat_made`
- Defense `comb = solo + assists`

Averages on season cards are per-game only where the spec lists AVG (rush AVG, rec AVG, punt AVG). Counting season totals stay totals, matching football season lines rather than NBA per-game averages.

Dual-threat extras are null unless the sample sum of the extra counting stat is > 0.

- [ ] **Step 4: Run test to verify it passes**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_stats.py -v`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

---

### Task 4: Current-season NFL splits

**Files:**
- Create: `backend/app/domains/nfl/player_splits.py`
- Create: `backend/tests/test_nfl_player_splits.py`

**Interfaces:**
- Consumes: `season_line` from Task 3
- Produces: `season_splits(group: str, rows: list[dict], season: str, scores: dict[str, dict]) -> list[dict]`
- `scores[game_id]` has `home_score`, `away_score`, `home_team`, `away_team`

- [ ] **Step 1: Write the failing test**

```python
from app.domains.nfl.player_splits import season_splits

def test_splits_cover_location_result_month_conference_division_opponent() -> None:
    rows = [
        {"season_type": "REG", "week": 1, "game_id": "2026_01_HOU_PHI", "team": "HOU", "opponent_team": "PHI", "home_away": "away", "passing_yards": 250, "attempts": 30, "completions": 20, "passing_tds": 2, "passing_interceptions": 0, "date": "2026-09-13"},
        {"season_type": "REG", "week": 2, "game_id": "2026_02_HOU_IND", "team": "HOU", "opponent_team": "IND", "home_away": "home", "passing_yards": 300, "attempts": 32, "completions": 22, "passing_tds": 3, "passing_interceptions": 1, "date": "2026-09-20"},
    ]
    scores = {
        "2026_01_HOU_PHI": {"home_team": "PHI", "away_team": "HOU", "home_score": 20, "away_score": 17},
        "2026_02_HOU_IND": {"home_team": "HOU", "away_team": "IND", "home_score": 27, "away_score": 24},
    }
    groups = {group["title"]: group for group in season_splits("qb", rows, "2026", scores)}
    assert [row["label"] for row in groups["Location"]["rows"]] == ["Home", "Road"]
    assert [row["label"] for row in groups["Result"]["rows"]] == ["Wins", "Losses"]
    assert "September" in [row["label"] for row in groups["Month"]["rows"]]
    assert "AFC" in [row["label"] for row in groups["Conference"]["rows"]]
    assert "AFC South" in [row["label"] for row in groups["Division"]["rows"]]
    assert {row["label"] for row in groups["Opponent"]["rows"]} == {"IND", "PHI"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_splits.py -v`

Expected: FAIL with import error.

- [ ] **Step 3: Implement splits**

Regular-season rows only. Groups, in order: Overall, Location, Result, Month, Conference, Division, Opponent. Omit a group with no rows. Omit Result when `scores` is empty. Canonicalize opponent and team abbrevs with `canonical_nfl_abbrev`. Month uses the game `date` (`YYYY-MM-DD`). Division map:

- AFC East: BUF, MIA, NE, NYJ
- AFC North: BAL, CIN, CLE, PIT
- AFC South: HOU, IND, JAX, TEN
- AFC West: DEN, KC, LV, LAC
- NFC East: DAL, NYG, PHI, WAS/WSH
- NFC North: CHI, DET, GB, MIN
- NFC South: ATL, CAR, NO, TB
- NFC West: ARI, LA/LAR, SF, SEA

Each split row is `{"label", "gp", **season_line(...)}`.

- [ ] **Step 4: Run test to verify it passes**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_splits.py -v`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

---

### Task 5: Profile API

**Files:**
- Create: `backend/app/domains/nfl/schemas_player_profile.py`
- Create: `backend/app/domains/nfl/player_profile.py`
- Create: `backend/tests/test_nfl_player_profile.py`
- Modify: `backend/app/domains/nfl/routes.py`
- Modify: `backend/app/openapi_export.py`

**Interfaces:**
- Consumes: Tasks 2–4, ESPN athlete URL `https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/{id}`, NFL scoreboard helpers
- Produces: `get_player_profile(slug: str) -> NflPlayerProfileResponse`
- Produces: `EspnUnavailable`
- Produces: route `GET /api/nfl/players/{player_slug}/profile`

- [ ] **Step 1: Write the failing profile tests**

```python
async def test_known_slug_returns_bio_team_and_headshot(monkeypatch):
    profile = await get_player_profile("cj-stroud")
    assert profile.name == "C.J. Stroud"
    assert profile.team_abbrev == "HOU"
    assert profile.headshot_url.endswith("/players/full/4432577.png")
    assert profile.bio is not None
    assert profile.bio.position == "QB"

async def test_qb_season_uses_passing_fields(monkeypatch):
    profile = await get_player_profile("cj-stroud")
    assert profile.position_group == "qb"
    assert profile.season is not None
    assert profile.season.pass_yds is not None

async def test_last_five_includes_playoffs_season_does_not(monkeypatch):
    profile = await get_player_profile("cj-stroud")
    assert profile.games[0].week == 19
    assert profile.season is not None
    assert profile.season.gp == 16

async def test_unknown_slug_404(monkeypatch):
    with pytest.raises(LookupError):
        await get_player_profile("nobody-here")
    with pytest.raises(HTTPException) as err:
        await nfl_player_profile("nobody-here", Response())
    assert err.value.status_code == 404
```

Also add tests for WR receiving fields, missing cache with ESPN bio, ESPN-down 502, ambiguous slug 404, and next-game matching `JAC`/`WAS`/`LA` onto `JAX`/`WSH`/`LAR`. Monkeypatch ESPN JSON, roster index, nflverse table loads, and scoreboard the same way `test_nba_player_profile.py` does.

- [ ] **Step 2: Run test to verify it fails**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_profile.py -v`

Expected: FAIL with import error.

- [ ] **Step 3: Implement schema, assembler, and route**

Schema fields from the spec: `name`, `slug`, `team_abbrev`, `team_name`, `headshot_url`, `position_group`, `bio`, `season`, `career`, `seasons`, `splits`, `games`, `next_game`.

Assembler:

1. Resolve slug. No key + ESPN down → `EspnUnavailable`. No key otherwise → `LookupError`.
2. Load current `player_week`. Join ESPN id through roster `espn_id` → `gsis_id`.
3. Played games newest first. Last five includes `REG` and `POST`. Season and splits use `REG` only.
4. Stats-tab current and previous seasons from `player_reg` / `player_post`, plus previous-season cache. Older seasons and career from ESPN stats payload.
5. Bio from ESPN athlete payload, with roster fallback for jersey and position.
6. Next game from `get_today_scoreboard`, then up to 10 days of `get_scoreboard_for_date`. Match canonical team abbrev. Status `scheduled|live|halftime`.
7. Missing cache still returns ESPN identity with empty season, games, and splits.

Route mirrors NBA:

```python
@router.get("/nfl/players/{player_slug}/profile", response_model=NflPlayerProfileResponse)
async def nfl_player_profile(player_slug: str, response: Response) -> NflPlayerProfileResponse:
    response.headers["Cache-Control"] = "private, max-age=300"
    try:
        return await get_player_profile(player_slug)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Player not found", headers=_NO_STORE) from exc
    except EspnUnavailable as exc:
        raise HTTPException(status_code=502, detail="Player is temporarily unavailable", headers=_NO_STORE) from exc
```

Add `/api/nfl/players/{player_slug}/profile` to `REQUIRED_NFL_PATHS`.

- [ ] **Step 4: Run test to verify it passes**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_profile.py backend/tests/test_nfl_player_slug.py backend/tests/test_nfl_player_stats.py backend/tests/test_nfl_player_splits.py -v`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

---

### Task 6: Profile page overview, Stats, and Splits

**Files:**
- Modify: `frontend/src/shared/lib/api.ts`
- Modify: `frontend/openapi.json` and `frontend/src/shared/lib/api.schema.d.ts` via the existing generate command
- Create: `frontend/src/features/nfl/hooks/useNflPlayerProfile.ts`
- Create: `frontend/src/features/nfl/player/nflPlayerStats.ts`
- Create: `frontend/src/features/nfl/player/nflPlayerStats.test.ts`
- Create: `frontend/src/pages/NflPlayerProfilePage.tsx`
- Create: `frontend/src/pages/NflPlayerProfilePage.test.tsx`
- Modify: `frontend/src/app/AppRouter.tsx`

**Interfaces:**
- Consumes: Task 5 payload
- Produces: `fetchNflPlayerProfile(playerSlug: string)`
- Produces: `useNflPlayerProfile(playerSlug: string | undefined)`
- Produces: route `/nfl/players/:playerSlug`

- [ ] **Step 1: Write the failing page tests**

Follow `NbaPlayerProfilePage.test.tsx`. Fixture a QB and a WR.

```tsx
it("renders the QB overview", async () => {
  renderPage("cj-stroud");
  expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
  expect(screen.getByText("YDS")).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "Overview" })).toHaveAttribute("aria-selected", "true");
});

it("opens Stats from the query string", async () => {
  renderPage("cj-stroud", "?tab=stats");
  expect(screen.getByRole("tab", { name: "Stats" })).toHaveAttribute("aria-selected", "true");
});

it("shows Player not found on 404", async () => {
  renderPage("nobody-here", "", 404);
  expect(await screen.findByText("Player not found")).toBeInTheDocument();
});
```

`nflPlayerStats.test.ts` asserts QB labels include `CMP` and `RTG`, WR labels include `REC` and `TGT`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/pages/NflPlayerProfilePage.test.tsx src/features/nfl/player/nflPlayerStats.test.ts`

Expected: FAIL because the page does not exist.

- [ ] **Step 3: Implement the page**

Copy the NBA profile page structure: `GamesPageFrame`, back link to `/nfl/matchups` with history fallback, header, tabs, two-column overview, loading skeleton, 404 / unable-to-load states.

NFL differences:

- Team color from `gamesNflTeamColor`
- Team nickname from `nflTeamName`
- Logo from `nflTeamLogoUrl`
- Stat cells from `nflPlayerStats.ts`, keyed by `position_group`
- Season card title `{season.label} Regular Season`
- Last five uses the spec columns
- Empty season: `No games this season`
- Missing career: `Career stats unavailable`
- No counting stats: `Season stats unavailable`

Add the route in `AppRouter.tsx` next to the NFL game route.

Export OpenAPI after the backend route exists:

Run: `cd backend && PYTHONPATH=..:. .venv/bin/python -c "from app.openapi_export import export_openapi; export_openapi()"`

Then: `cd frontend && npm run generate:api`

Add `fetchNflPlayerProfile` beside `fetchNbaPlayerProfile`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/pages/NflPlayerProfilePage.test.tsx src/features/nfl/player/nflPlayerStats.test.ts src/pages/NbaPlayerProfilePage.test.tsx`

Expected: PASS. NBA profile tests still pass.

- [ ] **Step 5: Commit only if the user asks**

---

### Task 7: Props card on the NFL profile

**Files:**
- Create: `frontend/src/features/nfl/player/nflPlayerProps.ts`
- Create: `frontend/src/features/nfl/player/nflPlayerProps.test.ts`
- Modify: `frontend/src/pages/NflPlayerProfilePage.tsx`
- Modify: `frontend/src/pages/NflPlayerProfilePage.test.tsx`

**Interfaces:**
- Consumes: `useNflPropBoard`, `excludeStartedPropRows`, NFL canonical stat keys
- Produces: `groupPlayerPropLines(rows, player) -> PlayerPropLine[]`

- [ ] **Step 1: Write the failing tests**

```ts
it("keeps only this player's unstarted props", () => {
  const lines = groupPlayerPropLines(
    [
      row({ player_name: "C.J. Stroud", stat: "passing_yards", line: 245.5 }),
      row({ player_name: "Nico Collins", stat: "receiving_yards", line: 70.5 }),
    ],
    { name: "C.J. Stroud", slug: "cj-stroud" },
  );
  expect(lines.map((line) => line.stat)).toEqual(["passing_yards"]);
});
```

Page test: with a matching board row, **Props** is visible. With no rows, **Props** is absent.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/features/nfl/player/nflPlayerProps.test.ts src/pages/NflPlayerProfilePage.test.tsx`

Expected: FAIL

- [ ] **Step 3: Implement the props card**

Match the NBA props card: default book PrizePicks, bookmaker menu using `NBA_BOOK_CHIP_ORDER`, hide the card until a line has appeared, show `No lines` if a later book has none. Label NFL stats with readable names (`passing_yards` → `Pass Yds`). Drop started games with `excludeStartedPropRows`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/features/nfl/player/nflPlayerProps.test.ts src/pages/NflPlayerProfilePage.test.tsx`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

---

### Task 8: Link NFL names to the profile

**Files:**
- Create: `frontend/src/features/nfl/player/openPlayer.tsx`
- Create: `frontend/src/features/nfl/player/openPlayer.test.tsx`
- Modify: `frontend/src/pages/NflGameDetailPage.tsx`
- Modify: `frontend/src/pages/NflPropPicksPage.tsx`
- Modify: `frontend/src/features/nba/league/NbaPropPicksTable.tsx` so the name link can target NFL when an NFL provider is present
- Modify: `frontend/src/features/nfl/game/NflBoxScore.tsx`
- Modify: `frontend/src/features/nfl/game/NflGameLeaders.tsx`
- Modify: `frontend/src/features/nfl/game/NflTopPerformers.tsx`
- Modify: `frontend/src/features/nfl/game/NflTeamPreview.tsx`
- Modify: `frontend/src/features/nfl/game/NflProjectedStarters.tsx`
- Modify: `frontend/src/features/nfl/game/NflInjuryReport.tsx`
- Modify: matching tests

**Interfaces:**
- Produces: `NflOpenPlayerProvider`, `NflPlayerNameText`, `NflPlayerNameButton`
- Links go to `/nfl/players/${playerSlug(fullName)}`

- [ ] **Step 1: Write the failing link tests**

```tsx
it("links a box-score name to the NFL profile", () => {
  render(
    <MemoryRouter>
      <NflOpenPlayerProvider>
        <NflPlayerNameButton name="C.J. Stroud" />
      </NflOpenPlayerProvider>
    </MemoryRouter>,
  );
  expect(screen.getByRole("link", { name: "C.J. Stroud" })).toHaveAttribute(
    "href",
    "/nfl/players/cj-stroud",
  );
});
```

Add page-level assertions: NFL game detail box score, leaders, team preview, projected starters, injury report, and NFL props names are links. NBA profile link tests stay green. Without the provider, names stay unlinked.

`NbaPropPicksTable` is shared. Do not hardcode `/nba/players` for NFL. Either pass a `playerHref` prop or read an NFL context. NBA pages keep `/nba/players`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/features/nfl/player/openPlayer.test.tsx src/pages/NflGameDetailPage.test.tsx src/features/nfl`

Expected: FAIL

- [ ] **Step 3: Wire the links**

Copy NBA `openPlayer.tsx` into the NFL feature, pointing at `/nfl/players/`. Wrap `NflGameDetailPage` and `NflPropPicksPage` in `NflOpenPlayerProvider`. Leader and top-performer cards still display last name; the link uses full `name`. Team preview tables already have full `name`. A name that slugs to `""` stays plain text.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npx vitest run src/features/nfl src/pages/NflGameDetailPage.test.tsx src/pages/NflPlayerProfilePage.test.tsx src/pages/NbaPlayerProfilePage.test.tsx src/features/basketball/game/stats/openPlayer.test.tsx`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

---

### Task 9: Verify in the browser

**Files:**
- None, unless verification finds a bug

- [ ] **Step 1: Start API and frontend if they are not already running**

API: `cd backend && PYTHONPATH=..:. .venv/bin/uvicorn app.main:app --reload --port 8000`

Site: `cd frontend && npm run dev`

- [ ] **Step 2: Open a profile and the linking surfaces**

Open `http://localhost:5173/nfl/players/cj-stroud` or another current starter if that slug 404s. Confirm header, Overview / Stats / Splits, position stats, last five, and props if lines exist.

Open an NFL game page and the NFL props board. Click a player name and confirm it lands on that profile. Confirm an NBA player name still goes to `/nba/players/...`.

- [ ] **Step 3: Run the focused suites once more**

Run: `backend/.venv/bin/pytest backend/tests/test_nfl_player_profile.py backend/tests/test_nfl_player_slug.py backend/tests/test_nfl_player_stats.py backend/tests/test_nfl_player_splits.py backend/tests/test_nfl_scheduled_preview.py -v`

Run: `cd frontend && npx vitest run src/features/nfl src/pages/NflPlayerProfilePage.test.tsx src/pages/NflGameDetailPage.test.tsx src/pages/NbaPlayerProfilePage.test.tsx`

Expected: PASS
