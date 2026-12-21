import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { LeagueMatchupsPage } from "./LeagueMatchupsPage";

vi.mock("@/features/basketball/hooks/useWnbaScoreboard", () => ({
  useWnbaScoreboard: (dateEt?: string) => ({
    games: [],
    isLoading: false,
    hasNeverLoaded: false,
    data: { date: dateEt ?? "2026-08-01", games: [], fetched_at: "" },
  }),
}));

vi.mock("@/features/mlb/hooks/useMlbScoreboard", () => ({
  useMlbScoreboard: (dateEt?: string) => ({
    games: [],
    isLoading: false,
    hasNeverLoaded: false,
    data: { date: dateEt ?? "2026-08-01", games: [], fetched_at: "" },
  }),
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

  it("renders NFL live now and rest of the slate", () => {
    renderAt("/nfl/matchups");
    expect(screen.getByRole("heading", { name: "Live now" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Rest of the slate" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Chicago Bears")).toBeInTheDocument();
    expect(screen.queryByTestId("matchup-card-chevron")).not.toBeInTheDocument();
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
