import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TennisPropPicksPage } from "./TennisPropPicksPage";

const mockUseTennisPropBoard = vi.fn();

vi.mock("@/features/tennis/hooks/useTennisPropBoard", () => ({
  useTennisPropBoard: (...args: unknown[]) => mockUseTennisPropBoard(...args),
}));

const moneyline = {
  player_name: "Iga Swiatek",
  headshot_url: null,
  team_abbrev: null,
  opponent_abbrev: "Aryna Sabalenka",
  home_away: null,
  stat: "moneyline",
  market_label: "Moneyline",
  side: "win",
  line: null,
  game_id: null,
  game_start_at: "2099-10-23T23:30:00Z",
  anchor: {
    book: "draftkings",
    american: -150,
    url: null,
    line: null,
    devig_pct: null,
    over_american: null,
    under_american: null,
  },
  books: [
    { book: "polymarket", american: -145, url: null, line: null },
    { book: "fanduel", american: -140, url: null, line: null },
    { book: "pinnacle", american: -135, url: null, line: null },
  ],
  fair_pct: null,
  ip_pct: 58,
  opp_def_rank: null,
  opp_def_label: null,
  opp_pace_rank: null,
  opp_pace_label: null,
  hit_l5: 80,
  hit_l10: 70,
  hit_l15: 60,
  hit_h2h: 50,
};

function LocationSearch() {
  return <output aria-label="location search">{useLocation().search}</output>;
}

function renderPage(path = "/tennis/prop_picks") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <TennisPropPicksPage />
        <LocationSearch />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("TennisPropPicksPage", () => {
  beforeEach(() => {
    mockUseTennisPropBoard.mockReset();
    mockUseTennisPropBoard.mockReturnValue({
      data: { as_of: "now", warnings: [], rows: [moneyline] },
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

  it("defaults to DraftKings and shows ML for a moneyline row", async () => {
    const user = userEvent.setup();
    renderPage();

    expect(mockUseTennisPropBoard).toHaveBeenCalledWith("draftkings");
    expect(screen.getByTestId("line-cell")).toHaveTextContent("ML");
    expect(screen.getByTestId("odds-cell")).toHaveTextContent("-145");

    const filters = screen.getByLabelText("NBA prop picks filters");
    await user.click(
      within(filters).getByRole("button", { name: "Bookmaker (DraftKings)" }),
    );
    expect(screen.getByRole("option", { name: "PrizePicks" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "DraftKings" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Polymarket" })).toBeInTheDocument();

    await user.keyboard("{Escape}");
    await user.click(within(filters).getByRole("button", { name: "Over/Under" }));
    expect(screen.getByRole("option", { name: "Win" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Cover" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Over" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Under" })).toBeInTheDocument();
  });

  it("sets the book query parameter when PrizePicks is chosen", async () => {
    const user = userEvent.setup();
    renderPage();

    const filters = screen.getByLabelText("NBA prop picks filters");
    await user.click(
      within(filters).getByRole("button", { name: "Bookmaker (DraftKings)" }),
    );
    await user.click(screen.getByRole("option", { name: "PrizePicks" }));

    expect(mockUseTennisPropBoard).toHaveBeenLastCalledWith("prizepicks");
    expect(screen.getByLabelText("location search")).toHaveTextContent(
      "?book=prizepicks",
    );
  });

  it("labels the bookmaker control when Polymarket is the selected book", () => {
    renderPage("/tennis/prop_picks?book=polymarket");

    expect(mockUseTennisPropBoard).toHaveBeenCalledWith("polymarket");
    expect(
      screen.getByRole("button", { name: "Bookmaker (Polymarket)" }),
    ).toBeInTheDocument();
  });

  it("clears the book query parameter when DraftKings is chosen", async () => {
    const user = userEvent.setup();
    renderPage("/tennis/prop_picks?book=prizepicks");

    const filters = screen.getByLabelText("NBA prop picks filters");
    await user.click(
      within(filters).getByRole("button", { name: "Bookmaker (PrizePicks)" }),
    );
    await user.click(screen.getByRole("option", { name: "DraftKings" }));

    expect(mockUseTennisPropBoard).toHaveBeenLastCalledWith("draftkings");
    expect(screen.getByLabelText("location search")).toBeEmptyDOMElement();
  });
});
