# NFL Games Status Order Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On `/nfl/matchups`, drop Live now / Rest of the slate and show one card grid ordered live, then upcoming, then finished.

**Architecture:** `MatchupsPanel` already supports `layout="status-order"`. NBA already passes that prop. NFL passes the same prop. The panel default stays Live now / Rest of the slate, so WNBA and MLB stay unchanged. No API changes.

**Tech Stack:** React, Vitest, Testing Library.

## Global Constraints

- NFL Games route stays `/nfl/matchups`.
- No group headings on the NFL Games page.
- Cards stay in the existing two-column grid.
- Order: live and halftime, then upcoming (`scheduled`, including postponed, canceled, delayed, and suspended), then finished (`final`).
- Within each group, keep the current scoreboard order.
- Empty groups do not render.
- Loading, empty, and error copy stay the same: skeletons, `No games on this slate`, and `Unable to load games`.
- League pills, card links, and NFL date navigation stay unchanged. NFL still only offers dates that have games.
- NBA keeps `layout="status-order"`.
- WNBA and MLB keep Live now / Rest of the slate.
- Halftime stays with live, matching `isInProgressStatus`.
- No API or scoreboard payload changes.
- Tests first. Do not commit unless the user asks.

## File map

- Modify: `frontend/src/pages/LeagueMatchupsPage.tsx` — NFL passes `layout="status-order"`.
- Modify: `frontend/src/pages/LeagueMatchupsPage.test.tsx` — NFL order test; NBA still asserts status-order; WNBA and MLB still expect old headings.
- Unchanged: `frontend/src/features/basketball/league/MatchupsPanel.tsx` — status-order layout already exists.
- Unchanged: `frontend/src/features/basketball/league/MatchupsPanel.test.tsx` — default and status-order panel tests already exist.

---

### Task 1: Use status-order on the NFL Games page

**Files:**
- Modify: `frontend/src/pages/LeagueMatchupsPage.tsx`
- Modify: `frontend/src/pages/LeagueMatchupsPage.test.tsx`

**Interfaces:**
- Consumes: `MatchupsPanel` prop `layout?: "sections" | "status-order"`; default `"sections"`
- Produces: `/nfl/matchups` renders `MatchupsPanel` with `layout="status-order"`

- [ ] **Step 1: Write the failing tests**

In `frontend/src/pages/LeagueMatchupsPage.test.tsx`, replace the static WNBA and MLB mocks with hoisted mocks so those pages can return a mixed slate:

```tsx
const wnbaScoreboardGames = [
  {
    id: "wnba-live",
    espn_event_id: "20",
    league: "wnba",
    status: "live",
    status_label: "Q2 4:12",
    away: {
      abbrev: "GSV",
      name: "Golden State Valkyries",
      score: 54,
      logo_url: null,
    },
    home: {
      abbrev: "ATL",
      name: "Atlanta Dream",
      score: 51,
      logo_url: null,
    },
  },
  {
    id: "wnba-final",
    espn_event_id: "21",
    league: "wnba",
    status: "final",
    status_label: "Final",
    away: {
      abbrev: "NYL",
      name: "New York Liberty",
      score: 81,
      logo_url: null,
    },
    home: {
      abbrev: "DAL",
      name: "Dallas Wings",
      score: 77,
      logo_url: null,
    },
  },
];

const mlbScoreboardGames = [
  {
    id: "mlb-live",
    espn_event_id: "30",
    league: "mlb",
    status: "live",
    status_label: "Top 5",
    away: {
      abbrev: "NYY",
      name: "New York Yankees",
      score: 3,
      logo_url: null,
    },
    home: {
      abbrev: "BOS",
      name: "Boston Red Sox",
      score: 2,
      logo_url: null,
    },
  },
  {
    id: "mlb-final",
    espn_event_id: "31",
    league: "mlb",
    status: "final",
    status_label: "Final",
    away: {
      abbrev: "LAD",
      name: "Los Angeles Dodgers",
      score: 5,
      logo_url: null,
    },
    home: {
      abbrev: "SF",
      name: "San Francisco Giants",
      score: 4,
      logo_url: null,
    },
  },
];

const { useWnbaScoreboard } = vi.hoisted(() => ({
  useWnbaScoreboard: vi.fn(),
}));

const { useMlbScoreboard } = vi.hoisted(() => ({
  useMlbScoreboard: vi.fn(),
}));

vi.mock("@/features/basketball/hooks/useWnbaScoreboard", () => ({
  useWnbaScoreboard: (...args: unknown[]) => useWnbaScoreboard(...args),
}));

vi.mock("@/features/mlb/hooks/useMlbScoreboard", () => ({
  useMlbScoreboard: (...args: unknown[]) => useMlbScoreboard(...args),
}));
```

Remove the old static WNBA and MLB `vi.mock(...)` blocks that return empty games.

Replace `nflScoreboardGames` with a mixed slate in final / postponed / live order so the NFL test can assert reordering:

```tsx
const nflScoreboardGames = [
  {
    id: "espn-final",
    espn_event_id: "2",
    league: "nfl",
    status: "final",
    status_label: "Final",
    away: {
      abbrev: "SEA",
      name: "Seattle Seahawks",
      score: 20,
      logo_url: null,
    },
    home: {
      abbrev: "PHI",
      name: "Philadelphia Eagles",
      score: 23,
      logo_url: null,
    },
  },
  {
    id: "espn-sched",
    espn_event_id: "3",
    league: "nfl",
    status: "scheduled",
    status_label: "Postponed",
    away: {
      abbrev: "DAL",
      name: "Dallas Cowboys",
      score: null,
      logo_url: null,
    },
    home: {
      abbrev: "NYG",
      name: "New York Giants",
      score: null,
      logo_url: null,
    },
  },
  {
    id: "espn-live",
    espn_event_id: "1",
    league: "nfl",
    status: "live",
    status_label: "Q2 8:21",
    away: {
      abbrev: "CHI",
      name: "Chicago Bears",
      score: 14,
      logo_url: null,
    },
    home: {
      abbrev: "BUF",
      name: "Buffalo Bills",
      score: 17,
      logo_url: null,
    },
  },
];
```

In the existing `beforeEach`, add WNBA and MLB defaults that still return no games, so existing empty-slate tests keep passing:

```tsx
useWnbaScoreboard.mockReset();
useWnbaScoreboard.mockImplementation((dateEt?: string) => ({
  games: [],
  isLoading: false,
  hasNeverLoaded: false,
  data: { date: dateEt ?? "2026-08-01", games: [], fetched_at: "" },
}));
useMlbScoreboard.mockReset();
useMlbScoreboard.mockImplementation((dateEt?: string) => ({
  games: [],
  isLoading: false,
  hasNeverLoaded: false,
  data: { date: dateEt ?? "2026-08-01", games: [], fetched_at: "" },
}));
```

Replace the existing NFL headings test with:

```tsx
it("orders NFL games live, upcoming, then finished with no section headings", () => {
  renderAt("/nfl/matchups");
  expect(screen.queryByRole("heading", { name: "Live now" })).not.toBeInTheDocument();
  expect(
    screen.queryByRole("heading", { name: "Rest of the slate" }),
  ).not.toBeInTheDocument();
  expect(
    screen
      .getAllByText(/Chicago Bears|Dallas Cowboys|Seattle Seahawks/)
      .map((node) => node.textContent),
  ).toEqual(["Chicago Bears", "Dallas Cowboys", "Seattle Seahawks"]);
  expect(screen.queryByTestId("matchup-card-chevron")).not.toBeInTheDocument();
});
```

Keep the existing NBA status-order test unchanged.

Add these tests so WNBA and MLB still expect the old headings:

```tsx
it("renders WNBA live now and rest of the slate", () => {
  useWnbaScoreboard.mockReturnValue({
    games: wnbaScoreboardGames,
    isLoading: false,
    hasNeverLoaded: false,
    data: { date: "2026-08-01", games: wnbaScoreboardGames, fetched_at: "" },
  });
  renderAt("/wnba/matchups");
  expect(screen.getByRole("heading", { name: "Live now" })).toBeInTheDocument();
  expect(
    screen.getByRole("heading", { name: "Rest of the slate" }),
  ).toBeInTheDocument();
});

it("renders MLB live now and rest of the slate", () => {
  useMlbScoreboard.mockReturnValue({
    games: mlbScoreboardGames,
    isLoading: false,
    hasNeverLoaded: false,
    data: { date: "2026-08-01", games: mlbScoreboardGames, fetched_at: "" },
  });
  renderAt("/mlb/matchups");
  expect(screen.getByRole("heading", { name: "Live now" })).toBeInTheDocument();
  expect(
    screen.getByRole("heading", { name: "Rest of the slate" }),
  ).toBeInTheDocument();
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/pages/LeagueMatchupsPage.test.tsx`

Expected: FAIL on the NFL order test because NFL still uses the default sections layout, so `Live now` / `Rest of the slate` are present. WNBA and MLB heading tests should already pass.

- [ ] **Step 3: Write minimal implementation**

In `NflMatchupsPage` in `frontend/src/pages/LeagueMatchupsPage.tsx`, pass the existing layout:

```tsx
      <MatchupsPanel
        games={matchupGames}
        isLoading={isLoading || datesLoading}
        isError={hasNeverLoaded || datesFailed}
        layout="status-order"
      />
```

Leave WNBA and MLB `MatchupsPanel` calls unchanged. Leave the NBA `layout="status-order"` call unchanged. Do not edit `MatchupsPanel.tsx`.

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
cd frontend && npm test -- src/features/basketball/league/MatchupsPanel.test.tsx src/pages/LeagueMatchupsPage.test.tsx
cd frontend && npx tsc -b --pretty false
```

Expected: both Vitest files PASS, `tsc -b` exits 0.

- [ ] **Step 5: Browser check**

Open `http://localhost:5173/nfl/matchups`. Confirm there are no Live now / Rest of the slate headings, live cards appear first, upcoming next, finished last. Confirm NFL date nav still skips dates with no games. Open `/nba/matchups` and confirm it still uses status-order. Open `/wnba/matchups` and `/mlb/matchups` and confirm those pages still show the old headings when those groups have games.

- [ ] **Step 6: Commit only if the user asks**

Do not commit unless the user asks.
