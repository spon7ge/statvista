# NBA Games Status Order Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On `/nba/matchups`, drop Live now / Rest of the slate and show one card grid ordered live, then upcoming, then finished.

**Architecture:** `MatchupsPanel` keeps the current two-section layout by default. An optional `layout="status-order"` prop renders one unlabeled grid sorted from each card's `status`. Only the NBA Games page passes that prop. No API changes.

**Tech Stack:** React, Vitest, Testing Library.

## Global Constraints

- NBA Games route stays `/nba/matchups`.
- No group headings on the NBA Games page.
- Cards stay in the existing two-column grid.
- Order: live and halftime, then upcoming (`scheduled`, including postponed, canceled, delayed, and suspended), then finished (`final`).
- Within each group, keep the current scoreboard order.
- Empty groups do not render.
- Loading, empty, and error copy stay the same: skeletons, `No games on this slate`, and `Unable to load games`.
- Date navigation, league pills, and card links stay unchanged.
- WNBA, MLB, and NFL keep Live now / Rest of the slate.
- Halftime stays with live, matching `isInProgressStatus`.
- No API or scoreboard payload changes.
- Tests first. Do not commit unless the user asks.

## File map

- Modify: `frontend/src/features/basketball/league/MatchupsPanel.tsx` — optional `layout` prop and status-order grid.
- Modify: `frontend/src/features/basketball/league/MatchupsPanel.test.tsx` — NBA layout tests; default layout tests stay.
- Modify: `frontend/src/pages/LeagueMatchupsPage.tsx` — NBA passes `layout="status-order"`.
- Modify: `frontend/src/pages/LeagueMatchupsPage.test.tsx` — NBA order test; NFL still expects old headings.

---

### Task 1: Add status-order layout to MatchupsPanel

**Files:**
- Modify: `frontend/src/features/basketball/league/MatchupsPanel.tsx`
- Modify: `frontend/src/features/basketball/league/MatchupsPanel.test.tsx`

**Interfaces:**
- Consumes: `MatchupGame.status`, `isInProgressStatus(status)`
- Produces: `MatchupsPanel` prop `layout?: "sections" | "status-order"`; default `"sections"`

- [ ] **Step 1: Write the failing tests**

Add these games and tests to `frontend/src/features/basketball/league/MatchupsPanel.test.tsx`. Keep the existing default-layout tests unchanged.

```tsx
const scheduled: MatchupGame = {
  id: "sched-1",
  espnEventId: "3",
  league: "nba",
  status: "scheduled",
  statusLabel: "8:00 PM ET",
  away: { abbrev: "BOS", name: "Boston Celtics", score: null },
  home: { abbrev: "NYK", name: "New York Knicks", score: null },
};

const postponed: MatchupGame = {
  id: "ppd-1",
  espnEventId: "4",
  league: "nba",
  status: "scheduled",
  statusLabel: "Postponed",
  away: { abbrev: "MIA", name: "Miami Heat", score: null },
  home: { abbrev: "ORL", name: "Orlando Magic", score: null },
};

const laterLive: MatchupGame = {
  id: "live-2",
  espnEventId: "5",
  league: "nba",
  status: "halftime",
  statusLabel: "Halftime",
  away: { abbrev: "LAL", name: "Los Angeles Lakers", score: 50 },
  home: { abbrev: "GSW", name: "Golden State Warriors", score: 48 },
};

const laterFinal: MatchupGame = {
  id: "final-2",
  espnEventId: "6",
  league: "nba",
  status: "final",
  statusLabel: "Final",
  away: { abbrev: "DEN", name: "Denver Nuggets", score: 110 },
  home: { abbrev: "MIN", name: "Minnesota Timberwolves", score: 101 },
};

function cardNames() {
  return screen
    .getAllByText(
      /Golden State Valkyries|Atlanta Dream|Boston Celtics|Miami Heat|Los Angeles Lakers|Denver Nuggets/,
    )
    .map((node) => node.textContent);
}

it("orders status-order cards live, upcoming, then finished with no headings", () => {
  renderPanel(
    [finalGame, scheduled, live, postponed, laterFinal, laterLive],
    { layout: "status-order" },
  );
  expect(screen.queryByText("Live now")).not.toBeInTheDocument();
  expect(screen.queryByText("Rest of the slate")).not.toBeInTheDocument();
  expect(cardNames()).toEqual([
    "Golden State Valkyries",
    "Los Angeles Lakers",
    "Boston Celtics",
    "Miami Heat",
    "Atlanta Dream",
    "Denver Nuggets",
  ]);
});

it("keeps Live now and Rest of the slate when layout is omitted", () => {
  renderPanel([live, finalGame]);
  expect(screen.getByText("Live now")).toBeInTheDocument();
  expect(screen.getByText("Rest of the slate")).toBeInTheDocument();
});
```

The existing `"splits live and rest of the slate"` test already covers the default. The second new test is still required so a later default change fails here.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/features/basketball/league/MatchupsPanel.test.tsx`

Expected: FAIL because `layout` is not a `MatchupsPanel` prop and the panel still renders `Live now` / `Rest of the slate`.

- [ ] **Step 3: Write minimal implementation**

Update `frontend/src/features/basketball/league/MatchupsPanel.tsx` to:

```tsx
type MatchupsPanelProps = {
  games: MatchupGame[];
  isLoading?: boolean;
  isError?: boolean;
  layout?: "sections" | "status-order";
};

function orderByStatus(games: MatchupGame[]): MatchupGame[] {
  return [
    ...games.filter((game) => isInProgressStatus(game.status)),
    ...games.filter((game) => game.status === "scheduled"),
    ...games.filter((game) => game.status === "final"),
  ];
}

export function MatchupsPanel({
  games,
  isLoading = false,
  isError = false,
  layout = "sections",
}: MatchupsPanelProps) {
  const live = games.filter((game) => isInProgressStatus(game.status));
  const rest = games.filter((game) => !isInProgressStatus(game.status));
  const ordered = orderByStatus(games);

  return (
    <section className="space-y-8">
      {games.length === 0 ? (
        isLoading ? (
          <MatchupSkeletons />
        ) : (
          <p
            role={isError ? "status" : undefined}
            className="py-8 text-center text-sm"
          >
            {isError ? "Unable to load games" : "No games on this slate"}
          </p>
        )
      ) : layout === "status-order" ? (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {ordered.map((game) => (
            <MatchupGameCard key={game.id} game={game} />
          ))}
        </div>
      ) : (
        <div className="space-y-8">
          {live.length > 0 ? <Section label="Live now" games={live} /> : null}
          {rest.length > 0 ? (
            <Section label="Rest of the slate" games={rest} />
          ) : null}
        </div>
      )}
    </section>
  );
}
```

Leave `MatchupsDateNav`, `MatchupSkeletons`, and `Section` unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- src/features/basketball/league/MatchupsPanel.test.tsx`

Expected: PASS

- [ ] **Step 5: Commit only if the user asks**

Do not commit unless the user asks.

---

### Task 2: Use status-order on the NBA Games page

**Files:**
- Modify: `frontend/src/pages/LeagueMatchupsPage.tsx`
- Modify: `frontend/src/pages/LeagueMatchupsPage.test.tsx`

**Interfaces:**
- Consumes: `MatchupsPanel` `layout?: "sections" | "status-order"` from Task 1
- Produces: `/nba/matchups` renders `MatchupsPanel` with `layout="status-order"`

- [ ] **Step 1: Write the failing tests**

In `frontend/src/pages/LeagueMatchupsPage.test.tsx`, replace the static NBA mock with a hoisted mock, defaulting to no games so existing NBA empty-slate tests still pass:

```tsx
const nbaScoreboardGames = [
  {
    id: "nba-final",
    espn_event_id: "10",
    league: "nba",
    status: "final",
    status_label: "Final",
    away: {
      abbrev: "ATL",
      name: "Atlanta Hawks",
      score: 99,
      logo_url: null,
    },
    home: {
      abbrev: "BKN",
      name: "Brooklyn Nets",
      score: 101,
      logo_url: null,
    },
  },
  {
    id: "nba-sched",
    espn_event_id: "11",
    league: "nba",
    status: "scheduled",
    status_label: "Postponed",
    away: {
      abbrev: "MIA",
      name: "Miami Heat",
      score: null,
      logo_url: null,
    },
    home: {
      abbrev: "ORL",
      name: "Orlando Magic",
      score: null,
      logo_url: null,
    },
  },
  {
    id: "nba-live",
    espn_event_id: "12",
    league: "nba",
    status: "live",
    status_label: "Q2 4:12",
    away: {
      abbrev: "BOS",
      name: "Boston Celtics",
      score: 54,
      logo_url: null,
    },
    home: {
      abbrev: "NYK",
      name: "New York Knicks",
      score: 51,
      logo_url: null,
    },
  },
];

const { useNbaScoreboard } = vi.hoisted(() => ({
  useNbaScoreboard: vi.fn(),
}));

vi.mock("@/features/basketball/hooks/useNbaScoreboard", () => ({
  useNbaScoreboard: (...args: unknown[]) => useNbaScoreboard(...args),
}));
```

Remove the old static `vi.mock("@/features/basketball/hooks/useNbaScoreboard", ...)`.

In the existing `beforeEach`, add:

```tsx
useNbaScoreboard.mockReset();
useNbaScoreboard.mockImplementation((dateEt?: string) => ({
  games: [],
  isLoading: false,
  hasNeverLoaded: false,
  data: { date: dateEt ?? "2026-08-01", games: [], fetched_at: "" },
}));
```

Add this test:

```tsx
it("orders NBA games live, upcoming, then finished with no section headings", () => {
  useNbaScoreboard.mockReturnValue({
    games: nbaScoreboardGames,
    isLoading: false,
    hasNeverLoaded: false,
    data: { date: "2026-08-01", games: nbaScoreboardGames, fetched_at: "" },
  });
  renderAt("/nba/matchups");
  expect(screen.queryByRole("heading", { name: "Live now" })).not.toBeInTheDocument();
  expect(
    screen.queryByRole("heading", { name: "Rest of the slate" }),
  ).not.toBeInTheDocument();
  expect(
    screen
      .getAllByText(/Boston Celtics|Miami Heat|Atlanta Hawks/)
      .map((node) => node.textContent),
  ).toEqual(["Boston Celtics", "Miami Heat", "Atlanta Hawks"]);
});
```

Keep the existing NFL test that expects `Live now` and `Rest of the slate`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/pages/LeagueMatchupsPage.test.tsx`

Expected: FAIL because NBA still uses the default sections layout, so `Live now` / `Rest of the slate` are present and card order follows the mock array.

- [ ] **Step 3: Write minimal implementation**

In `NbaMatchupsPage` in `frontend/src/pages/LeagueMatchupsPage.tsx`, pass the new layout:

```tsx
      <MatchupsPanel
        games={matchupGames}
        isLoading={isLoading}
        isError={hasNeverLoaded}
        layout="status-order"
      />
```

Leave WNBA, MLB, and NFL `MatchupsPanel` calls unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
cd frontend && npm test -- src/features/basketball/league/MatchupsPanel.test.tsx src/pages/LeagueMatchupsPage.test.tsx
cd frontend && npx tsc -b --pretty false
```

Expected: both Vitest files PASS, `tsc -b` exits 0.

- [ ] **Step 5: Browser check**

Open `http://localhost:5173/nba/matchups`. Confirm there are no Live now / Rest of the slate headings, live cards appear first, upcoming next, finished last. Open `/wnba/matchups` and `/nfl/matchups` and confirm those pages still show the old headings when those groups have games.

- [ ] **Step 6: Commit only if the user asks**

Do not commit unless the user asks.
