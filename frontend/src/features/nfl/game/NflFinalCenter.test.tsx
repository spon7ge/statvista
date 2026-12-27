import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflFinalCenter } from "./NflFinalCenter";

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

describe("NflFinalCenter", () => {
  beforeEach(() => {
    fetchNflKalshiPrediction.mockReset();
    fetchNflKalshiPrediction.mockResolvedValue({
      espn_event_id: "401873139",
      source_label: "Kalshi",
      kickoff: "2026-12-22T18:00:00Z",
      as_of: "2026-12-22T21:05:00Z",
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
        { label: "Q4", start_ts: 1766429100 },
      ],
    });
  });

  it("renders the live summary shell under the final center", () => {
    renderCenter(
      <NflFinalCenter
        detail={buildNflGameDetailFixture({
          status: "final",
          statusLabel: "Final",
        })}
      />,
    );

    expect(screen.queryByTestId("nfl-live-center")).not.toBeInTheDocument();
    expect(screen.getByTestId("nfl-game-header-meta")).toHaveTextContent("Final");
    expect(screen.getByTestId("nfl-game-header-banner")).toBeInTheDocument();

    const boards = screen.getByTestId("nfl-game-boards");
    const main = within(boards).getByTestId("nfl-summary-main");
    const side = within(boards).getByTestId("nfl-summary-side");
    expect(main.parentElement).toHaveClass("@[648px]/game:grid-cols-2");
    expect(
      main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(within(main).queryByTestId("nfl-field")).not.toBeInTheDocument();
    expect(within(main).getByTestId("nfl-play-feed")).toBeInTheDocument();
    expect(within(side).getByTestId("nfl-quarter-score-card")).toBeInTheDocument();
    expect(within(side).getByTestId("nfl-kalshi-prediction")).toBeInTheDocument();
    expect(within(side).queryByTestId("wnba-game-flow")).not.toBeInTheDocument();
  });

  it("opens Passing, Rushing, and Receiving on the Boxscore tab", async () => {
    const user = userEvent.setup();
    renderCenter(
      <NflFinalCenter
        detail={buildNflGameDetailFixture({
          status: "final",
          statusLabel: "Final",
        })}
      />,
    );

    await user.click(screen.getByRole("tab", { name: "Boxscore" }));
    expect(screen.getByRole("table", { name: "Passing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Rushing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Receiving" })).toBeInTheDocument();
  });
});
