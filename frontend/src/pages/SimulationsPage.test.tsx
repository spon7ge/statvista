import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SimulationsPage } from "./SimulationsPage";

const GAME_ID = "401810001";

const scoreboard = {
  date: "2026-12-24",
  fetched_at: "2026-12-24T12:00:00Z",
  games: [
    {
      id: GAME_ID,
      espn_event_id: GAME_ID,
      league: "nba",
      status: "scheduled",
      status_label: "7:00 PM ET",
      start_time_et: "2026-12-24T19:00:00",
      venue: null,
      venue_city: null,
      away: {
        id: "18",
        abbrev: "NYK",
        name: "New York Knicks",
        logo_url: "https://a.espncdn.com/i/teamlogos/nba/500/scoreboard/ny.png",
      },
      home: {
        id: "2",
        abbrev: "BOS",
        name: "Boston Celtics",
        logo_url: "https://a.espncdn.com/i/teamlogos/nba/500/scoreboard/bos.png",
      },
    },
  ],
};

const odds = {
  as_of: "2026-12-24T18:00:00Z",
  sportsbook: "draftkings",
  error: null,
  games: [],
  book_boards: [
    {
      away_abbrev: "NYK",
      home_abbrev: "BOS",
      spread_team_abbrev: "BOS",
      spread_line: -4.5,
      total: 219.5,
      away_moneyline: 150,
      home_moneyline: -170,
      game_date: "2026-12-24",
      sportsbook: "draftkings",
      board: null,
    },
  ],
};

function player(
  key: string,
  name: string,
  minutes: number,
  starter = true,
) {
  return {
    key,
    name,
    position: "G",
    starter,
    gtd: false,
    injury_status: null,
    default_minutes: minutes,
    in_rotation: minutes > 0,
    pts: 10,
    reb: 4,
    ast: 3,
  };
}

const setup = {
  espn_event_id: GAME_ID,
  status: "scheduled",
  start_time_et: "2026-12-24T19:00:00",
  game_date: "2026-12-24",
  away: {
    abbrev: "NYK",
    name: "New York",
    players: [
      player("brunson", "Jalen Brunson", 40),
      player("anunoby", "OG Anunoby", 38),
      player("towns", "Karl-Anthony Towns", 36),
      player("hart", "Josh Hart", 34),
      player("bridges", "Mikal Bridges", 32),
      player("bench-a", "Bench Guard", 60, false),
    ],
  },
  home: {
    abbrev: "BOS",
    name: "Boston",
    players: [
      player("tatum", "Jayson Tatum", 38),
      player("white", "Derrick White", 36),
      player("george", "Paul George", 34),
      player("pritchard", "Payton Pritchard", 32),
      player("queta", "Neemias Queta", 30),
      player("hauser", "Sam Hauser", 40, false),
      player("kornet", "Luke Kornet", 30, false),
    ],
  },
  market_margin: 4.5,
  market_total: 219.5,
  books: ["draftkings", "fanduel"],
  engine: {
    mode: "placeholder",
    is_placeholder: true,
    supports_score_target: true,
  },
};

const run = {
  run_id: "run-1",
  runs: 10000,
  as_of: "2026-12-24T19:01:00Z",
  engine: setup.engine,
  setup: { event_id: GAME_ID, minutes: {}, score: null, score_mode: "model" },
  score_mode: "model",
  away_score: 106,
  home_score: 112,
  away_win_pct: 0.32,
  home_win_pct: 0.68,
  home_margin: 6,
  total: 217.1,
  cover_pct: 0.55,
  over_pct: 0.44,
  market_margin: 4.5,
  market_total: 219.5,
  margin_hist: [
    { start: -3, end: 0, count: 10 },
    { start: 0, end: 3, count: 20 },
  ],
  total_hist: [
    { start: 210, end: 214, count: 12 },
    { start: 214, end: 218, count: 18 },
  ],
  box_score: [
    {
      key: "tatum",
      name: "Jayson Tatum",
      team: "home",
      minutes: 38,
      pts: 27.9,
      reb: 7.8,
      ast: 7.4,
      threes: 3.4,
      pts_p10: 19,
      pts_p90: 37,
    },
  ],
  lineup_changed: false,
  odds_as_of: "2026-12-24T18:00:00Z",
};

const bets = {
  run_id: "run-1",
  book: "draftkings",
  as_of: "2026-12-24T18:00:00Z",
  stale: false,
  stale_message: null,
  props_unavailable: false,
  props_message: null,
  lineup_changed: false,
  score_targeted: false,
  bets: [
    {
      kind: "prop",
      market: "points",
      bet: "Under 16.5 points",
      player_key: "anunoby",
      player_name: "OG Anunoby",
      stat: "points",
      side: "under",
      line: 16.5,
      book: "draftkings",
      american: -130,
      ev: 0.108,
      simulated: 0.63,
      implied: 0.57,
      best_price: { book: "novig", american: -124 },
    },
  ],
};

const oneGame = {
  run_id: "run-1",
  n: 0,
  away_score: 101,
  home_score: 118,
  players: [
    {
      key: "tatum",
      name: "Jayson Tatum",
      team: "home",
      minutes: 38,
      points: 31,
      rebounds: 8,
      assists: 6,
      threes: 4,
    },
  ],
};

type Handler = (url: string, init?: RequestInit) => unknown;

function listedFrom(
  games: Array<{
    id: string;
    espn_event_id: string;
    start_time_et: string;
    status?: string;
    away: { abbrev: string; name: string; logo_url: string | null };
    home: { abbrev: string; name: string; logo_url: string | null };
    away_score?: number | null;
    home_score?: number | null;
    model_away_score?: number | null;
    model_home_score?: number | null;
    close_margin?: number | null;
    close_total?: number | null;
    pregame_saved?: boolean;
  }>,
  date = "2026-12-24",
) {
  return {
    date,
    games: games.map((game) => ({
      id: game.id,
      espn_event_id: game.espn_event_id,
      start_time_et: game.start_time_et,
      game_date: date,
      status: game.status,
      away: game.away,
      home: game.home,
      away_score: game.away_score,
      home_score: game.home_score,
      model_away_score: game.model_away_score,
      model_home_score: game.model_home_score,
      close_margin: game.close_margin,
      close_total: game.close_total,
      pregame_saved: game.pregame_saved,
    })),
  };
}

function slateGames(count: number) {
  return Array.from({ length: count }, (_, index) => {
    const n = index + 1;
    return {
      ...scoreboard.games[0],
      id: `40181000${n}`,
      espn_event_id: `40181000${n}`,
      start_time_et: `2026-12-24T${String(12 + n).padStart(2, "0")}:00:00`,
      away: {
        ...scoreboard.games[0].away,
        abbrev: `A${n}`,
        name: `Away ${n}`,
      },
      home: {
        ...scoreboard.games[0].home,
        abbrev: `H${n}`,
        name: `Home ${n}`,
      },
    };
  });
}

function json(data: unknown, status = 200) {
  return Promise.resolve({
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  });
}

function mockMatchMedia(matches: boolean) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches,
    media: query,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

function mockFetch(handler: Handler) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo, init?: RequestInit) => {
      const url = String(input);
      const result = await handler(url, init);
      if (
        result &&
        typeof result === "object" &&
        "ok" in result &&
        "status" in result
      ) {
        return result;
      }
      return {
        ok: true,
        status: 200,
        json: async () => result,
      };
    }),
  );
}

function defaultHandler(url: string, init?: RequestInit) {
  if (url.includes("/api/nba/simulations/games")) {
    return listedFrom(scoreboard.games);
  }
  if (url.includes("/api/nba/odds/today")) return odds;
  if (url.includes("/setup")) return setup;
  if (url.includes("/ready")) return null;
  if (url.includes("/bets")) return bets;
  if (url.includes("/games/")) return oneGame;
  if (init?.method === "POST") return run;
  throw new Error(`unexpected fetch ${url}`);
}

function LocationSearch() {
  return <output aria-label="location search">{useLocation().search}</output>;
}

function renderPage(path = "/simulations") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SimulationsPage />
      <LocationSearch />
    </MemoryRouter>,
  );
}

describe("SimulationsPage", () => {
  beforeEach(() => {
    mockMatchMedia(true);
    // The chosen book is remembered, so one test can change the next one's book.
    localStorage.clear();
    mockFetch(defaultHandler);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows no upcoming games", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return { date: "2026-12-24", games: [] };
      }
      return defaultHandler(url);
    });
    renderPage();
    expect(
      await screen.findByText(
        "New games appear when RotoWire posts projected lineups, usually around midnight Eastern.",
      ),
    ).toBeInTheDocument();
  });

  it("lays upcoming games out four per row", async () => {
    renderPage();
    const card = await screen.findByRole("button", {
      name: /New York Knicks/,
    });
    expect(card.parentElement).toHaveClass("grid", "grid-cols-4");
    expect(card.parentElement).not.toHaveClass("grid-cols-2");
    expect(card.parentElement).not.toHaveClass("min-[720px]:grid-cols-3");
  });

  it("shows two upcoming games in one row on narrow screens", async () => {
    mockMatchMedia(false);
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom(slateGames(4));
      }
      return defaultHandler(url);
    });
    renderPage();
    const card = await screen.findByRole("button", { name: /Away 1/ });
    expect(card.parentElement).toHaveClass("grid-cols-2");
    expect(screen.getByRole("button", { name: /Away 2/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Away 3/ }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "More games" })).toBeInTheDocument();
  });

  it("hides game arrows when there are four or fewer upcoming games", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom(slateGames(4));
      }
      return defaultHandler(url);
    });
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Away 1/ }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /Away / })).toHaveLength(4);
    expect(
      screen.queryByRole("button", { name: "More games" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Previous games" }),
    ).not.toBeInTheDocument();
  });

  it("shows four games in one row and pages the rest with arrows", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom(slateGames(6));
      }
      return defaultHandler(url);
    });
    const user = userEvent.setup();
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Away 1/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Away 4/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Away 5/ }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Previous games" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "More games" }));
    expect(screen.getByRole("button", { name: /Away 5/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Away 6/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Away 1/ }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "More games" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Previous games" }));
    expect(screen.getByRole("button", { name: /Away 1/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Away 5/ }),
    ).not.toBeInTheDocument();
  });

  it("shows odds when ESPN uses NO and the sportsbook uses NOP", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom([
          {
            ...scoreboard.games[0],
            away: {
              ...scoreboard.games[0].away,
              abbrev: "NO",
              name: "New Orleans Pelicans",
            },
            home: {
              ...scoreboard.games[0].home,
              abbrev: "BKN",
              name: "Brooklyn Nets",
            },
          },
        ]);
      }
      if (url.includes("/api/nba/odds/today")) {
        return {
          ...odds,
          book_boards: [
            {
              ...odds.book_boards[0],
              away_abbrev: "NOP",
              home_abbrev: "BKN",
              spread_team_abbrev: "BKN",
              spread_line: -2,
              total: 223.5,
            },
          ],
        };
      }
      return defaultHandler(url);
    });
    renderPage();
    const card = await screen.findByRole("button", {
      name: /New Orleans Pelicans/,
    });
    expect(card).toHaveTextContent("BKN -2, total 223.5");
  });

  it("keeps today's games on the slate from live through final", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom([
          { ...scoreboard.games[0], status: "live" },
          {
            ...scoreboard.games[0],
            id: "401810002",
            espn_event_id: "401810002",
            status: "final",
            away: {
              ...scoreboard.games[0].away,
              name: "Miami Heat",
            },
            home: {
              ...scoreboard.games[0].home,
              name: "Chicago Bulls",
            },
          },
        ]);
      }
      return defaultHandler(url);
    });
    renderPage();
    const live = await screen.findByRole("button", { name: /New York Knicks/ });
    const done = screen.getByRole("button", { name: /Miami Heat/ });
    expect(live).toHaveTextContent("Live");
    expect(done).toHaveTextContent("Final");
  });

  it("shows team logos and names on upcoming games", async () => {
    renderPage();
    const card = await screen.findByRole("button", {
      name: /New York Knicks/,
    });
    expect(card).toHaveTextContent("Boston Celtics");
    expect(card).not.toHaveTextContent("NYK");
    const logos = card.querySelectorAll("img");
    expect(logos).toHaveLength(2);
    expect(logos[0]).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nba/500/scoreboard/ny.png",
    );
    expect(logos[1]).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nba/500/scoreboard/bos.png",
    );
  });

  it("shows team logos and names in lineups, score, and box score", async () => {
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByLabelText("New York lineup")).toBeInTheDocument();
    expect(screen.getByLabelText("Boston lineup")).toBeInTheDocument();
    expect(screen.getByText("New York")).toBeInTheDocument();
    expect(screen.getByText("Boston")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Boston" })).toHaveClass(
      "font-[family-name:var(--font-ui)]",
    );
    const lineupLogos = document.querySelectorAll(
      '[aria-label="New York lineup"] img, [aria-label="Boston lineup"] img',
    );
    expect(lineupLogos.length).toBeGreaterThanOrEqual(2);

    await user.click(screen.getByRole("button", { name: "Simulate game" }));
    const score = await screen.findByLabelText("Projected score");
    expect(score).toHaveTextContent("New York");
    expect(score).toHaveTextContent("Boston");
    expect(score.querySelectorAll("img")).toHaveLength(2);

    const box = screen.getByLabelText("Box score");
    expect(within(box).getByRole("button", { name: /New York/ })).toBeInTheDocument();
    expect(within(box).getByRole("button", { name: /Boston/ })).toBeInTheDocument();
  });

  it("picks a game into the URL and runs a placeholder", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(
      await screen.findByRole("button", { name: /New York Knicks/ }),
    );
    expect(screen.getByLabelText("location search")).toHaveTextContent(
      `game=${GAME_ID}`,
    );
    expect(await screen.findByRole("button", { name: "Simulate game" })).toBeInTheDocument();
    expect(screen.queryByText("NFL")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Simulate game" }));
    expect(
      await screen.findByText(
        "Sample results. These numbers come from a placeholder, not a real simulation.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Sample bets at DraftKings")).toBeInTheDocument();
    expect(screen.getByText("Under 16.5 points")).toBeInTheDocument();
  });

  it("hides the sample notice for a real engine", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: {
            mode: "real",
            is_placeholder: false,
            supports_score_target: true,
          },
        };
      }
      if (init?.method === "POST") {
        return {
          ...run,
          engine: {
            mode: "real",
            is_placeholder: false,
            supports_score_target: true,
          },
        };
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(await screen.findByText("Best value at DraftKings")).toBeInTheDocument();
    expect(screen.queryByText(/Sample results/)).not.toBeInTheDocument();
  });

  it("shows Coming soon when the engine is off", async () => {
    mockFetch((url) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: {
            mode: "off",
            is_placeholder: false,
            supports_score_target: false,
          },
        };
      }
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByRole("button", { name: "Coming soon" }),
    ).toBeDisabled();
  });

  it("rules a player out, changes minutes, sets a score, resets, and shows stale results", async () => {
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(await screen.findByText("Sample bets at DraftKings")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Jayson Tatum" }));
    await user.click(screen.getByRole("button", { name: "Rule out" }));
    expect(screen.getByRole("button", { name: /Reset \d+ changes?/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Derrick White" }));
    await user.click(screen.getByRole("button", { name: "More minutes for Derrick White" }));
    expect(
      screen.getByText(
        "You changed the setup. The results below are from your last run.",
      ),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Custom" }));
    expect(screen.getByLabelText("Winner and margin")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Reset \d+ changes?/ }));
    expect(screen.queryByRole("button", { name: /Reset \d+ changes?/ })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Custom" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("shows Underdog when setup lists that book", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return { ...setup, books: ["draftkings", "underdog"] };
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(
      await screen.findByRole("button", { name: /Underdog/ }),
    ).toBeInTheDocument();
  });

  it("switches books without posting another run", async () => {
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    await screen.findByText("Sample bets at DraftKings");
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    const postsBefore = fetchMock.mock.calls.filter(
      (call) => (call[1] as RequestInit | undefined)?.method === "POST",
    ).length;
    await user.click(screen.getByRole("button", { name: /FanDuel/ }));
    await waitFor(() => {
      expect(screen.getByText("Sample bets at FanDuel")).toBeInTheDocument();
    });
    const postsAfter = fetchMock.mock.calls.filter(
      (call) => (call[1] as RequestInit | undefined)?.method === "POST",
    ).length;
    expect(postsAfter).toBe(postsBefore);
  });

  it("shows one simulated game", async () => {
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    await screen.findByLabelText("Box score");
    expect(
      within(screen.getByLabelText("Box score")).getByText("Jayson Tatum"),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "One game" }));
    expect(await screen.findByRole("button", { name: "Show another" })).toBeInTheDocument();
    expect(screen.getAllByText("31").length).toBeGreaterThan(0);
  });

  it("covers empty, stale, and busy states", async () => {
    const user = userEvent.setup();
    mockFetch((url, init) => {
      if (url.includes("/bets")) {
        return { ...bets, bets: [], stale: false };
      }
      return defaultHandler(url, init);
    });
    const first = renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(await screen.findByText("No positive-EV bets")).toBeInTheDocument();
    first.unmount();

    mockFetch((url, init) => {
      if (url.includes("/bets")) {
        return {
          ...bets,
          stale: true,
          stale_message: "draftkings odds are out of date",
          bets: [],
        };
      }
      return defaultHandler(url, init);
    });
    const second = renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(
      await screen.findByText("DraftKings odds are out of date"),
    ).toBeInTheDocument();
    second.unmount();

    mockFetch((url, init) => {
      if (init?.method === "POST") {
        return Promise.resolve({
          ok: false,
          status: 429,
          json: async () => ({}),
        });
      }
      return defaultHandler(url, init);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(
      await screen.findByText("The simulation is busy. Try again in a moment."),
    ).toBeInTheDocument();
  });

  it("shows the tomorrow props gap and still lists game-line bets", async () => {
    mockFetch((url, init) => {
      if (url.includes("/bets")) {
        return {
          ...bets,
          props_unavailable: true,
          props_message: "Player props for this game aren't available yet.",
          bets: [
            {
              kind: "total",
              market: "total",
              bet: "Under 219.5 total",
              player_key: null,
              player_name: null,
              stat: null,
              side: "under",
              line: 219.5,
              book: "draftkings",
              american: -105,
              ev: 0.102,
              simulated: 0.56,
              implied: 0.51,
              best_price: { book: "novig", american: -103 },
            },
          ],
        };
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(
      await screen.findByText("Player props for this game aren't available yet."),
    ).toBeInTheDocument();
    expect(screen.getByText("Under 219.5 total")).toBeInTheDocument();
    expect(screen.getByLabelText("Projected score")).toBeInTheDocument();
  });

  it("shows no odds yet while keeping the score and box score", async () => {
    mockFetch((url, init) => {
      if (url.includes("/bets")) {
        return Promise.resolve({
          ok: false,
          status: 502,
          json: async () => ({}),
        });
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(await screen.findByText("No odds yet")).toBeInTheDocument();
    expect(screen.getByLabelText("Projected score")).toBeInTheDocument();
    expect(screen.getByLabelText("Box score")).toBeInTheDocument();
  });

  it("runs nba_v1 with 2,000 games and hides game-line value", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: {
            mode: "nba_v1",
            is_placeholder: false,
            supports_score_target: true,
            uses_market_lines: true,
            runs: 2000,
            data_date: "2026-12-13",
            data_stale: true,
          },
        };
      }
      if (init?.method === "POST") {
        return {
          ...run,
          runs: 2000,
          score_mode: "vegas",
          setup: { ...run.setup, score_mode: "vegas" },
          cover_pct: null,
          over_pct: null,
          data_date: "2026-12-13",
          data_stale: true,
          engine: {
            mode: "nba_v1",
            is_placeholder: false,
            supports_score_target: true,
            uses_market_lines: true,
            runs: 2000,
            data_date: "2026-12-13",
            data_stale: true,
          },
        };
      }
      if (url.includes("/bets")) {
        return {
          ...bets,
          bets: bets.bets.filter((row) => row.kind === "prop"),
        };
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(
      await screen.findByText(
        /Spread, total and moneyline bets are only rated with My model/,
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Game lines" })).not.toBeInTheDocument();
    expect(screen.queryByText(/covers /)).not.toBeInTheDocument();
    expect(screen.queryByText(/Over hits /)).not.toBeInTheDocument();
    expect(screen.queryByText(/Sample results/)).not.toBeInTheDocument();
    expect(screen.getByText("Data 2026-12-13")).toHaveClass("text-[#d4af37]");
  });

  it("selects My model and leaves Simulate game enabled when odds are missing", async () => {
    mockFetch((url) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          market_margin: null,
          market_total: null,
          engine: {
            mode: "nba_v1",
            is_placeholder: false,
            supports_score_target: true,
            uses_market_lines: true,
            runs: 2000,
          },
        };
      }
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByRole("button", { name: "Simulate game" }),
    ).toBeEnabled();
    expect(screen.getByRole("button", { name: "Vegas line" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "My model" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(
      screen.getByText("Odds for this game aren't out yet."),
    ).toBeInTheDocument();
  });

  it("says simulations are unavailable when nba_v1 returns 503", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: {
            mode: "nba_v1",
            is_placeholder: false,
            supports_score_target: true,
            uses_market_lines: true,
            runs: 2000,
          },
        };
      }
      if (init?.method === "POST") {
        return json({ detail: "Simulations are temporarily unavailable." }, 503);
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(
      await screen.findByText("Simulations are temporarily unavailable."),
    ).toBeInTheDocument();
  });

  it("uses the game page heading font on result cards", async () => {
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    const bets = await screen.findByRole("heading", {
      name: "Sample bets at DraftKings",
    });
    const margin = screen.getByRole("heading", { name: /by / });
    expect(bets.closest(".game-section")).not.toBeNull();
    expect(margin.closest(".game-section")).not.toBeNull();
  });

  it("drops a run that finishes after another game was picked", async () => {
    const OTHER_ID = "401810002";
    let finish: (value: unknown) => void = () => {};
    mockFetch((url, init) => {
      if (url.includes("/api/nba/simulations/games")) {
        const [first] = scoreboard.games;
        return listedFrom([
          first,
          {
            ...first,
            id: OTHER_ID,
            espn_event_id: OTHER_ID,
            away: { abbrev: "LAL", name: "Los Angeles Lakers", logo_url: null },
            home: { abbrev: "DEN", name: "Denver Nuggets", logo_url: null },
          },
        ]);
      }
      if (url.includes(`${OTHER_ID}/setup`)) {
        return {
          ...setup,
          espn_event_id: OTHER_ID,
          away: { ...setup.away, abbrev: "LAL", name: "Los Angeles" },
          home: { ...setup.home, abbrev: "DEN", name: "Denver" },
        };
      }
      if (init?.method === "POST") {
        return new Promise((resolve) => {
          finish = resolve;
        });
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(screen.getByRole("button", { name: /Running/ })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: /Los Angeles Lakers/ }));
    expect(
      await screen.findByRole("button", { name: "Simulate game" }),
    ).toBeEnabled();
    await act(async () => finish(run));
    expect(screen.queryByLabelText("Projected score")).not.toBeInTheDocument();
  });

  it("shows a finished default run without pressing Run", async () => {
    mockFetch((url, init) =>
      url.includes("/ready") ? run : defaultHandler(url, init),
    );
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByLabelText("Projected score")).toBeInTheDocument();
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    expect(
      fetchMock.mock.calls.some(
        (call) => (call[1] as RequestInit | undefined)?.method === "POST",
      ),
    ).toBe(false);
  });

  it("keeps the old-results notice when Reset follows a custom run", async () => {
    const notice =
      "You changed the setup. The results below are from your last run.";
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Jayson Tatum" }));
    await user.click(screen.getByRole("button", { name: "Rule out" }));
    await user.click(screen.getByRole("button", { name: "Simulate game" }));
    await screen.findByLabelText("Projected score");
    expect(screen.queryByText(notice)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Reset \d+ changes?/ }));
    expect(screen.getByText(notice)).toBeInTheDocument();
  });

  it("labels the charts from their own bars and uses the team's points range", async () => {
    mockFetch((url, init) =>
      init?.method === "POST"
        ? {
            ...run,
            home_score_p10: 98,
            home_score_p90: 126,
            margin_hist: [
              { start: -48, end: 0, count: 10 },
              { start: 0, end: 51, count: 20 },
            ],
            total_hist: [
              { start: 160, end: 220, count: 12 },
              { start: 220, end: 280, count: 18 },
            ],
          }
        : defaultHandler(url, init),
    );
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    for (const label of ["NYK by 48", "Even", "BOS by 51", "160", "220", "280"]) {
      expect(await screen.findByText(label)).toBeInTheDocument();
    }
    expect(screen.getByText("98–126")).toBeInTheDocument();
  });

  it("only highlights bets that clear the margin of error, and filters combos", async () => {
    const [bet] = bets.bets;
    mockFetch((url, init) =>
      url.includes("/bets")
        ? {
            ...bets,
            bets: [
              { ...bet, ev_error: 0.019 },
              {
                ...bet,
                bet: "OG Anunoby over 20.5 pts rebs",
                stat: "pts_rebs",
                line: 20.5,
                ev: 0.012,
                ev_error: 0.019,
              },
            ],
          }
        : defaultHandler(url, init),
    );
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    expect(await screen.findByText("+10.8%")).toHaveClass("text-[#6fe3b0]");
    expect(screen.getByText("+1.2%")).not.toHaveClass("text-[#6fe3b0]");
    expect(screen.getAllByText("±1.9")).toHaveLength(2);
    await user.click(screen.getByRole("button", { name: "Combos" }));
    expect(screen.getByText("Over 20.5 pts rebs")).toBeInTheDocument();
    expect(screen.queryByText("Under 16.5 points")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Rebounds" }));
    expect(
      screen.getByText("No positive-EV bets in this market"),
    ).toBeInTheDocument();
  });

  it("hides the last book's bets while the next book loads", async () => {
    mockFetch((url, init) =>
      url.includes("book=fanduel")
        ? new Promise(() => {})
        : defaultHandler(url, init),
    );
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    await screen.findByText("Under 16.5 points");
    await user.click(screen.getByRole("button", { name: /FanDuel/ }));
    expect(screen.getByText("Loading odds")).toBeInTheDocument();
    expect(screen.queryByText("Under 16.5 points")).not.toBeInTheDocument();
  });

  it("keeps zero-minute players off the out list until the full roster is shown", async () => {
    const user = userEvent.setup();
    const withRoster = {
      ...setup,
      home: {
        ...setup.home,
        players: [
          ...setup.home.players,
          player("deep", "Deep Bench", 0, false),
          { ...player("hurt", "Hurt Player", 0, false), injury_status: "Out" },
        ],
      },
    };
    mockFetch((url, init) =>
      url.includes("/setup") ? withRoster : defaultHandler(url, init),
    );
    renderPage(`/simulations?game=${GAME_ID}`);
    const boston = await screen.findByLabelText("Boston lineup");
    expect(within(boston).getByText("Hurt Player")).toBeInTheDocument();
    expect(within(boston).queryByText("Deep Bench")).not.toBeInTheDocument();
    expect(within(boston).queryByRole("button", { name: "Put back" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Show full roster" }));
    expect(within(boston).getByText("Deep Bench")).toBeInTheDocument();
  });

  it("swaps, cancels, rules out a starter, puts them back, and resets", async () => {
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    const boston = await screen.findByLabelText("Boston lineup");
    expect(within(boston).getByText("Starting five")).toBeInTheDocument();
    expect(within(boston).getAllByText(/^\d+m/).length).toBeGreaterThanOrEqual(5);

    await user.click(within(boston).getByRole("button", { name: "Jayson Tatum" }));
    expect(
      screen.getByText("Pick a bench player to start instead"),
    ).toBeInTheDocument();
    await user.click(within(boston).getByRole("button", { name: "Jayson Tatum" }));
    expect(
      screen.queryByText("Pick a bench player to start instead"),
    ).not.toBeInTheDocument();

    await user.click(within(boston).getByRole("button", { name: "Jayson Tatum" }));
    await user.click(
      screen.getByRole("button", { name: "Swap Jayson Tatum with Sam Hauser" }),
    );
    expect(within(boston).getByRole("button", { name: "Sam Hauser" })).toBeInTheDocument();
    expect(
      within(boston)
        .getByText("Starting five")
        .parentElement?.textContent,
    ).toContain("Sam Hauser");

    await user.click(within(boston).getByRole("button", { name: "Derrick White" }));
    await user.click(screen.getByRole("button", { name: "Rule out" }));
    expect(within(boston).getByText("Out")).toBeInTheDocument();
    expect(within(boston).getByRole("button", { name: "Put back" })).toBeInTheDocument();
    await user.click(within(boston).getByRole("button", { name: "Put back" }));
    expect(within(boston).queryByRole("button", { name: "Put back" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Reset \d+ changes?/ }));
    expect(within(boston).getByRole("button", { name: "Jayson Tatum" })).toBeInTheDocument();
    expect(within(boston).getByText("1")).toBeInTheDocument();
    expect(within(boston).getByText("5")).toBeInTheDocument();
    expect(within(boston).queryByText("6")).not.toBeInTheDocument();
    const minuteLabels = [...boston.querySelectorAll("span")]
      .map((node) => node.textContent || "")
      .filter((text) => /^\d+m/.test(text));
    const total = minuteLabels.reduce(
      (sum, text) => sum + Number.parseInt(text, 10),
      0,
    );
    expect(total).toBe(240);
  });

  it("shows the old-results notice after changing the score mode", async () => {
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    await screen.findByLabelText("Projected score");
    await user.click(screen.getByRole("button", { name: "Custom" }));
    expect(
      screen.getByText(
        "You changed the setup. The results below are from your last run.",
      ),
    ).toBeInTheDocument();
  });

  it("shows Game lines only for a My model run", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: {
            mode: "nba_v1",
            is_placeholder: false,
            supports_score_target: true,
            uses_market_lines: true,
            runs: 10000,
          },
        };
      }
      if (init?.method === "POST") {
        const body = JSON.parse(String(init.body || "{}")) as {
          score_mode?: string;
        };
        return {
          ...run,
          score_mode: body.score_mode ?? "vegas",
          setup: { ...run.setup, score_mode: body.score_mode ?? "vegas" },
          engine: {
            mode: "nba_v1",
            is_placeholder: false,
            supports_score_target: true,
            uses_market_lines: true,
            runs: 10000,
          },
        };
      }
      return defaultHandler(url, init);
    });
    const user = userEvent.setup();
    renderPage(`/simulations?game=${GAME_ID}`);
    await user.click(await screen.findByRole("button", { name: "Simulate game" }));
    await screen.findByLabelText("Projected score");
    expect(screen.queryByRole("button", { name: "Game lines" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "My model" }));
    await user.click(screen.getByRole("button", { name: "Simulate game" }));
    expect(await screen.findByRole("button", { name: "Game lines" })).toBeInTheDocument();
  });

  it("hides visitor controls and keeps lineups read-only", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: { ...setup.engine, custom_runs: false, game_bets: false },
        };
      }
      if (url.includes("/ready")) {
        return {
          ...run,
          engine: { ...run.engine, custom_runs: false, game_bets: false },
        };
      }
      return defaultHandler(url, init);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByLabelText("New York lineup")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Simulate game" })).not.toBeInTheDocument();
    expect(screen.queryByText("Score")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Reset/ })).not.toBeInTheDocument();
    expect(
      screen.queryByText(
        "Tap a player to swap them, change their minutes or rule them out.",
      ),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Jayson Tatum" }),
    ).not.toBeInTheDocument();
    expect(
      within(screen.getByLabelText("Boston lineup")).getByText("Jayson Tatum"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show full roster" })).toBeInTheDocument();
    expect(
      await screen.findByText(
        "Average of 10,000 simulated games, using My model.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Last run .+\. Runs again when RotoWire changes a lineup\./),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Game lines" })).not.toBeInTheDocument();
  });

  it("says results are usually ready before 9 AM Eastern", async () => {
    vi.useFakeTimers({ now: new Date("2026-12-26T08:30:00-05:00"), toFake: ["Date"] });
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: { ...setup.engine, custom_runs: false, game_bets: false },
        };
      }
      return defaultHandler(url, init);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByText("Results are usually ready by 9 AM Eastern."),
    ).toBeInTheDocument();
    vi.useRealTimers();
  });

  it("says the simulation is still running after 9 AM Eastern", async () => {
    vi.useFakeTimers({ now: new Date("2026-12-26T10:00:00-05:00"), toFake: ["Date"] });
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: { ...setup.engine, custom_runs: false, game_bets: false },
        };
      }
      return defaultHandler(url, init);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByText("The simulation for this game is still running."),
    ).toBeInTheDocument();
    vi.useRealTimers();
  });

  it("keeps old results and hides bets while a lineup update is running", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: { ...setup.engine, custom_runs: false, game_bets: false },
        };
      }
      if (url.includes("/ready")) {
        return {
          ...run,
          updating: true,
          engine: { ...run.engine, custom_runs: false, game_bets: false },
        };
      }
      if (url.includes("/bets")) {
        return { ...bets, updating: true, bets: [] };
      }
      return defaultHandler(url, init);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByLabelText("Projected score")).toBeInTheDocument();
    expect(
      screen.getByText("A lineup changed. New results are on the way."),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Bets are back when the new run finishes."),
    ).toBeInTheDocument();
    expect(screen.queryByText("Under 16.5 points")).not.toBeInTheDocument();
  });

  it("calls ready again and never posts when bets return 404", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) {
        return {
          ...setup,
          engine: { ...setup.engine, custom_runs: false, game_bets: false },
        };
      }
      if (url.includes("/ready")) {
        return {
          ...run,
          engine: { ...run.engine, custom_runs: false, game_bets: false },
        };
      }
      if (url.includes("/bets")) return json({ detail: "run not found" }, 404);
      return defaultHandler(url, init);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByLabelText("Projected score")).toBeInTheDocument();
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    await waitFor(() => {
      expect(
        fetchMock.mock.calls.filter((call) => String(call[0]).includes("/ready"))
          .length,
      ).toBeGreaterThan(1);
    });
    expect(
      fetchMock.mock.calls.some(
        (call) => (call[1] as RequestInit | undefined)?.method === "POST",
      ),
    ).toBe(false);
  });

  it("says a typed game link is not available yet", async () => {
    mockFetch((url, init) => {
      if (url.includes("/setup")) return json({ detail: "This game isn't available yet." }, 404);
      return defaultHandler(url, init);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByText("This game isn't available yet."),
    ).toBeInTheDocument();
  });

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
    expect(card).not.toHaveTextContent("BOS -4.5");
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
    expect(screen.getAllByText("Close: BOS by 5.5").length).toBeGreaterThan(0);
    expect(screen.getByText("Close total 222.5")).toBeInTheDocument();
    expect(screen.queryByText(/Vegas:/)).not.toBeInTheDocument();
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
    expect(screen.queryByText(/Vegas:/)).not.toBeInTheDocument();
  });

  it("grades a finished game when the games list fails", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return json({ detail: "unavailable" }, 500);
      }
      if (url.includes("/setup")) {
        return { ...setup, status: "final" };
      }
      if (url.includes("/ready")) {
        return {
          ...run,
          actual_away_score: 113,
          actual_home_score: 123,
          close_margin: 5.5,
          close_total: 222.5,
        };
      }
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(await screen.findByText("Actual 113-123")).toBeInTheDocument();
    expect(screen.getAllByText("Close: BOS by 5.5").length).toBeGreaterThan(0);
    expect(screen.getByText("Close total 222.5")).toBeInTheDocument();
  });

  it("says the pregame prediction was not saved when the games list fails", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return json({ detail: "unavailable" }, 500);
      }
      if (url.includes("/setup")) {
        return { ...setup, status: "final" };
      }
      if (url.includes("/ready")) return null;
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByText("The pregame prediction was not saved."),
    ).toBeInTheDocument();
  });

  it("keeps the last pre-tip run on a finished visitor game", async () => {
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
      if (url.includes("/setup")) {
        return {
          ...setup,
          status: "final",
          engine: { ...setup.engine, custom_runs: false, game_bets: false },
        };
      }
      if (url.includes("/ready")) {
        return {
          ...run,
          actual_away_score: 113,
          actual_home_score: 123,
          close_margin: 5.5,
          close_total: 222.5,
          engine: { ...run.engine, custom_runs: false, game_bets: false },
        };
      }
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByText(/Last run .+\. The last pre-tip run is kept\./),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Runs again when RotoWire changes a lineup/),
    ).not.toBeInTheDocument();
  });

  it("shows an error when a finished game ready request fails", async () => {
    mockFetch((url) => {
      if (url.includes("/api/nba/simulations/games")) {
        return listedFrom([
          { ...scoreboard.games[0], status: "final", pregame_saved: true },
        ]);
      }
      if (url.includes("/setup")) {
        return { ...setup, status: "final" };
      }
      if (url.includes("/ready")) {
        return json({ detail: "unavailable" }, 500);
      }
      return defaultHandler(url);
    });
    renderPage(`/simulations?game=${GAME_ID}`);
    expect(
      await screen.findByText("Could not load the pregame prediction."),
    ).toBeInTheDocument();
    expect(
      screen.queryByText("The pregame prediction was not saved."),
    ).not.toBeInTheDocument();
  });
});
