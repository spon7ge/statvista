import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { LeagueMatchupsPage } from "./LeagueMatchupsPage";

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

const { useNflScoreboard, useNflGameDates } = vi.hoisted(() => ({
  useNflScoreboard: vi.fn(),
  useNflGameDates: vi.fn(),
}));

vi.mock("@/features/nfl/hooks/useNflScoreboard", () => ({
  useNflScoreboard: (...args: unknown[]) => useNflScoreboard(...args),
}));

vi.mock("@/features/nfl/hooks/useNflGameDates", () => ({
  useNflGameDates: () => useNflGameDates(),
}));

const useWnbaOdds = vi.fn(() => ({ data: undefined }));
vi.mock("@/features/basketball/hooks/useWnbaOdds", () => ({
  useWnbaOdds: (...args: unknown[]) => useWnbaOdds(...args),
}));

vi.mock("@/shared/lib/matchupSlateDate", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/shared/lib/matchupSlateDate")>();
  return { ...actual, slateEtDate: () => "2026-08-01" };
});

function LocationSearch() {
  return <output aria-label="location search">{useLocation().search}</output>;
}

function renderAt(path: string) {
  const client = new QueryClient();
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route
            path="/wnba/matchups"
            element={<LeagueMatchupsPage league="wnba" />}
          />
          <Route
            path="/mlb/matchups"
            element={<LeagueMatchupsPage league="mlb" />}
          />
          <Route
            path="/nba/matchups"
            element={<LeagueMatchupsPage league="nba" />}
          />
          <Route
            path="/nfl/matchups"
            element={<LeagueMatchupsPage league="nfl" />}
          />
        </Routes>
        <LocationSearch />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("LeagueMatchupsPage date nav", () => {
  beforeEach(() => {
    useNbaScoreboard.mockReset();
    useNbaScoreboard.mockImplementation((dateEt?: string) => ({
      games: [],
      isLoading: false,
      hasNeverLoaded: false,
      data: { date: dateEt ?? "2026-08-01", games: [], fetched_at: "" },
    }));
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
    useNflGameDates.mockReset();
    useNflScoreboard.mockReset();
    useNflGameDates.mockReturnValue({
      dates: ["2026-07-30", "2026-08-01", "2026-08-02"],
      isLoading: false,
      hasNeverLoaded: false,
    });
    useNflScoreboard.mockImplementation(
      (dateEt?: string, options?: { enabled?: boolean }) => {
        const enabled = options?.enabled ?? true;
        return {
          games: enabled ? nflScoreboardGames : [],
          isLoading: false,
          hasNeverLoaded: false,
          data: enabled
            ? {
                date: dateEt ?? "2026-08-01",
                games: nflScoreboardGames,
                fetched_at: "",
              }
            : undefined,
        };
      },
    );
  });

  it("reserves a 300px right rail on the Games page", () => {
    renderAt("/mlb/matchups");
    const section = screen.getByRole("heading", { name: "Games" }).closest("section");
    expect(section).toHaveClass("sm:pl-2", "md:pr-0");
    expect(section).not.toHaveClass("mx-auto", "md:pr-32");
    const rail = section?.parentElement?.parentElement?.querySelector(
      "[data-right-column]",
    );
    expect(rail).toHaveClass("hidden", "md:block", "w-[300px]", "shrink-0");
    expect(
      section?.compareDocumentPosition(rail!) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("puts the Today control on the same row as league pills", () => {
    renderAt("/mlb/matchups");
    const header = screen.getByTestId("matchups-header");
    expect(
      within(header).getByRole("navigation", { name: "Leagues" }),
    ).toBeInTheDocument();
    expect(within(header).getByRole("button", { name: "Today" })).toBeInTheDocument();
  });

  it("writes ?date when moving off today and clears it returning", async () => {
    const user = userEvent.setup();
    renderAt("/wnba/matchups");
    expect(screen.getByRole("button", { name: "Today" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /previous day/i }));
    expect(screen.getByRole("button", { name: "Jul 31" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Jul 31" }));
    expect(screen.getByRole("button", { name: "Today" })).toBeInTheDocument();
  });

  it("writes ?date on NBA matchups when moving off today", async () => {
    const user = userEvent.setup();
    renderAt("/nba/matchups");
    expect(screen.getByRole("button", { name: "Today" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /previous day/i }));
    expect(screen.getByRole("button", { name: "Jul 31" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Jul 31" }));
    expect(screen.getByRole("button", { name: "Today" })).toBeInTheDocument();
  });

  it("does not fetch WNBA odds for matchups cards", () => {
    useWnbaOdds.mockClear();
    renderAt("/wnba/matchups");
    expect(useWnbaOdds).not.toHaveBeenCalled();
  });

  it("switches to MLB and NBA matchups from the header pills", async () => {
    const user = userEvent.setup();
    renderAt("/wnba/matchups");
    const header = screen.getByTestId("matchups-header");
    expect(
      within(header).getByRole("link", { name: "WNBA" }),
    ).toHaveAttribute("aria-current", "page");

    await user.click(within(header).getByRole("link", { name: "MLB" }));
    expect(screen.getByRole("button", { name: "Today" })).toBeInTheDocument();
    expect(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "MLB",
      }),
    ).toHaveAttribute("aria-current", "page");

    await user.click(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "NBA",
      }),
    );
    expect(screen.queryByText(/NBA games coming soon/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText(/no games on this slate/i)).toBeInTheDocument();
    expect(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "NBA",
      }),
    ).toHaveAttribute("aria-current", "page");
  });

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
    expect(
      screen.getByRole("link", { name: /chicago bears/i }),
    ).toHaveAttribute("href", "/nfl/games/1");
    expect(
      screen.queryByRole("link", { name: /dallas cowboys/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: /seattle seahawks/i }),
    ).not.toBeInTheDocument();
  });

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

  it("moves NFL date nav across game dates only", async () => {
    const user = userEvent.setup();
    renderAt("/nfl/matchups");
    await user.click(screen.getByRole("button", { name: /previous day/i }));
    expect(screen.getByRole("button", { name: "Thu, Jul 30" })).toBeInTheDocument();
  });

  it("waits for the NFL date list before loading today's scoreboard", () => {
    useNflGameDates.mockReturnValue({
      dates: [],
      isLoading: true,
      hasNeverLoaded: false,
    });
    renderAt("/nfl/matchups");
    expect(useNflScoreboard).toHaveBeenCalled();
    expect(useNflScoreboard.mock.calls.at(-1)?.[1]).toEqual({ enabled: false });
    expect(screen.queryByText("Chicago Bears")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Loading games")).toBeInTheDocument();
  });

  it("replaces a no-game NFL ?date= with today when today has games", async () => {
    renderAt("/nfl/matchups?date=2026-08-03");
    await waitFor(() => {
      expect(screen.getByLabelText("location search")).toHaveTextContent("");
    });
  });

  it("replaces a no-game NFL ?date= with the default later game date", async () => {
    useNflGameDates.mockReturnValue({
      dates: ["2026-07-30", "2026-08-02"],
      isLoading: false,
      hasNeverLoaded: false,
    });
    renderAt("/nfl/matchups?date=2026-08-03");
    await waitFor(() => {
      expect(screen.getByLabelText("location search")).toHaveTextContent(
        "?date=2026-08-02",
      );
    });
  });
});
