import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { NflPropPicksPage } from "./NflPropPicksPage";

const mockUseNflPropBoard = vi.fn();

vi.mock("@/features/nfl/hooks/useNflPropBoard", () => ({
  useNflPropBoard: (...args: unknown[]) => mockUseNflPropBoard(...args),
}));

function row(over: Partial<ApiNbaPropBoardRow> = {}): ApiNbaPropBoardRow {
  return {
    player_name: "C.J. Stroud",
    headshot_url: null,
    team_abbrev: "HOU",
    opponent_abbrev: "PHI",
    home_away: "away",
    stat: "passing_yards",
    market_label: "Over 249.5 Passing Yards",
    side: "over",
    line: 249.5,
    game_id: "401873140",
    game_start_at: "2099-12-25T01:15:00Z",
    anchor: {
      book: "prizepicks",
      american: -137,
      url: null,
      line: 249.5,
      devig_pct: null,
      over_american: -137,
      under_american: -137,
    },
    books: [
      { book: "draftkings", american: -110, url: null, line: 249.5 },
      { book: "fanduel", american: -108, url: null, line: 249.5 },
      { book: "pinnacle", american: -105, url: null, line: 249.5 },
      { book: "kalshi", american: -102, url: null, line: 249.5 },
      { book: "polymarket", american: -101, url: null, line: 249.5 },
      { book: "bovada", american: -104, url: null, line: 249.5 },
      { book: "hardrock", american: -106, url: null, line: 249.5 },
      { book: "fanatics", american: -107, url: null, line: 249.5 },
      { book: "betmgm", american: -109, url: null, line: 249.5 },
    ],
    fair_pct: null,
    ip_pct: 55,
    opp_def_rank: null,
    opp_def_label: null,
    opp_pace_rank: null,
    opp_pace_label: null,
    hit_l5: 80,
    hit_l10: 70,
    hit_l15: 60,
    hit_h2h: 50,
    ...over,
  };
}

const stroud = row();
const hurts = row({
  player_name: "Jalen Hurts",
  team_abbrev: "PHI",
  opponent_abbrev: "HOU",
  home_away: "home",
  game_id: "401873140",
});
const mahomes = row({
  player_name: "Patrick Mahomes",
  team_abbrev: "KC",
  opponent_abbrev: "LAC",
  home_away: "home",
  game_id: "401873141",
});

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/nfl/prop_picks"]}>
        <NflPropPicksPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("NflPropPicksPage", () => {

  it("shows when the displayed odds were last pulled", () => {
    const now = new Date();
    mockUseNflPropBoard.mockReturnValue({
      data: {
        as_of: new Date(now.getTime()).toISOString(),
        odds_as_of: "2020-01-02T23:15:00Z",
        warnings: [],
        rows: [stroud],
      },
      isLoading: false,
      isError: false,
    });
    const view = renderPage();

    const header = screen.getByRole("heading", { name: "Props" }).parentElement!;
    expect(within(header).getByText("Odds as of Jan 2, 3:15 PM")).toBeInTheDocument();
    view.unmount();

    mockUseNflPropBoard.mockReturnValue({
      data: { as_of: now.toISOString(), odds_as_of: null, warnings: [], rows: [stroud] },
      isLoading: false,
      isError: false,
    });
    const missing = renderPage();
    expect(screen.queryByText(/Odds as of/)).not.toBeInTheDocument();
    missing.unmount();

    mockUseNflPropBoard.mockReturnValue({
      data: undefined,
      isLoading: true,
      isError: false,
    });
    renderPage();
    expect(screen.queryByText(/Odds as of/)).not.toBeInTheDocument();
  });

  beforeEach(() => {
    mockUseNflPropBoard.mockReset();
    mockUseNflPropBoard.mockReturnValue({
      data: { as_of: "now", warnings: [], rows: [stroud, hurts, mahomes] },
      isLoading: false,
      isError: false,
    });
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
  });

  it("shows the Game filter and lists NFL matchups", async () => {
    const user = userEvent.setup();
    renderPage();

    const filters = screen.getByLabelText("NBA prop picks filters");
    expect(within(filters).getByRole("button", { name: "Game" })).toBeInTheDocument();

    await user.click(within(filters).getByRole("button", { name: "Game" }));
    expect(screen.getByRole("option", { name: "HOU @ PHI" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "LAC @ KC" })).toBeInTheDocument();
  });

  it("filters the board by game", async () => {
    const user = userEvent.setup();
    renderPage();

    const filters = screen.getByLabelText("NBA prop picks filters");
    await user.click(within(filters).getByRole("button", { name: "Game" }));
    await user.click(screen.getByRole("option", { name: "HOU @ PHI" }));

    expect(screen.getByText("C.J. Stroud")).toBeInTheDocument();
    expect(screen.getByText("Jalen Hurts")).toBeInTheDocument();
    expect(screen.queryByText("Patrick Mahomes")).not.toBeInTheDocument();
  });

  it("links NFL props names to the player profile", () => {
    renderPage();

    expect(screen.getByRole("link", { name: "C.J. Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
    expect(screen.getByRole("link", { name: "Jalen Hurts" })).toHaveAttribute(
      "href",
      "/nfl/players/jalen-hurts",
    );
  });
});
