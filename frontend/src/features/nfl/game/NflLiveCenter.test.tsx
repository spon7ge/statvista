import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflLiveCenter } from "./NflLiveCenter";

const fetchNflKalshiPrediction = vi.fn();

vi.mock("@/features/nfl/hooks/useNflGameLines", () => ({
  useNflGameLines: () => ({ data: { books: [] }, isPending: false }),
}));

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNflKalshiPrediction: (...args: unknown[]) =>
      fetchNflKalshiPrediction(...args),
  };
});

function renderCenter(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("NflLiveCenter", () => {
  beforeEach(() => {
    fetchNflKalshiPrediction.mockReset();
    fetchNflKalshiPrediction.mockResolvedValue({
      espn_event_id: "401873139",
      source_label: "Kalshi",
      kickoff: "2026-12-22T18:00:00Z",
      as_of: "2026-12-22T20:12:00Z",
      away_win_pct: 61,
      home_win_pct: 39,
      timeline: [
        { ts: 1766426400, away_win_pct: 55, home_win_pct: 45 },
        { ts: 1766428200, away_win_pct: 61, home_win_pct: 39 },
      ],
      unavailable_reason: null,
      period_markers: [
        { label: "Q1", start_ts: 1766426400 },
        { label: "Q2", start_ts: 1766427300 },
        { label: "Q3", start_ts: 1766428200 },
      ],
    });
  });

  it("puts the field and feed on the left and the game rail on the right", () => {
    renderCenter(<NflLiveCenter detail={buildNflGameDetailFixture()} />);

    const boards = screen.getByTestId("nfl-game-boards");
    expect(boards).toHaveAttribute("role", "tabpanel");
    const main = within(boards).getByTestId("nfl-summary-main");
    const side = within(boards).getByTestId("nfl-summary-side");
    expect(main.parentElement).toHaveClass("@[648px]/game:grid-cols-2");
    expect(main.parentElement).not.toHaveClass("lg:grid-cols-2");
    expect(
      main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    const field = within(main).getByTestId("nfl-field");
    const feed = within(main).getByTestId("nfl-play-feed");
    expect(
      field.compareDocumentPosition(feed) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    const quarter = within(side).getByTestId("nfl-quarter-score-card");
    expect(side.firstElementChild).toBe(quarter);
    const winProb = within(side).getByTestId("nfl-kalshi-prediction");
    const performers = within(side).getByRole("heading", {
      name: "Top Performers",
    });
    const teamStats = within(side).getByTestId("nfl-team-stats-card");
    const gameInfo = within(side).getByTestId("nfl-game-info");
    expect(within(side).queryByTestId("wnba-game-flow")).not.toBeInTheDocument();
    expect(
      within(side).getByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("nfl-game-header-meta")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-game-header-banner")).toHaveClass(
      "sticky",
      "h-[90px]",
    );
    expect(screen.getByTestId("nfl-game-header-tabs")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-field")).toHaveClass("nba-board");
    expect(screen.getByTestId("nfl-play-feed")).toHaveClass("nba-board");
    expect(screen.getByTestId("nfl-quarter-score-card")).toHaveClass("!p-0");
    expect(screen.getByTestId("nfl-team-stats-card")).toHaveClass("!p-0");
    expect(screen.getByTestId("nfl-top-performer-card-pass")).toHaveTextContent(
      "DeVito",
    );
    expect(screen.getByTestId("nfl-top-performer-card-rush")).toHaveTextContent(
      "Walker",
    );
    expect(screen.getByText(/Head Official/)).toBeInTheDocument();
    for (const [earlier, later] of [
      [quarter, winProb],
      [winProb, screen.getByTestId("nfl-line-tracker")],
      [screen.getByTestId("nfl-line-tracker"), performers],
      [performers, teamStats],
      [teamStats, gameInfo],
    ] as const) {
      expect(
        earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }
  });

  it("shows Predictions even when ESPN win probability is missing", () => {
    renderCenter(
      <NflLiveCenter
        detail={buildNflGameDetailFixture({ winProbability: null })}
      />,
    );

    expect(screen.getByTestId("nfl-kalshi-prediction")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("wnba-game-flow")).not.toBeInTheDocument();
  });

  it("opens Passing, Rushing, and Receiving on the Boxscore tab", async () => {
    const user = userEvent.setup();
    renderCenter(<NflLiveCenter detail={buildNflGameDetailFixture()} />);

    await user.click(screen.getByRole("tab", { name: "Boxscore" }));
    expect(screen.getByRole("table", { name: "Passing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Rushing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Receiving" })).toBeInTheDocument();
  });
});
