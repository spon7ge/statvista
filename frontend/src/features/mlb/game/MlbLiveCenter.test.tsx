import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MlbLiveCenter } from "./MlbLiveCenter";
import { mlbLiveDetail } from "../lib/testFixtures";

const fetchMlbKalshiPrediction = vi.fn();

vi.mock("@/features/mlb/hooks/useMlbGameLines", () => ({
  useMlbGameLines: () => ({ data: { books: [] }, isPending: false }),
}));

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchMlbKalshiPrediction: (...args: unknown[]) =>
      fetchMlbKalshiPrediction(...args),
  };
});

function renderCenter(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
  );
}

describe("MlbLiveCenter", () => {
  beforeEach(() => {
    fetchMlbKalshiPrediction.mockReset();
    fetchMlbKalshiPrediction.mockResolvedValue({
      mlb_game_pk: mlbLiveDetail.mlbGamePk,
      source_label: "Kalshi",
      kickoff: mlbLiveDetail.startTime,
      as_of: "2026-08-02T23:40:00Z",
      away_win_pct: 61,
      home_win_pct: 39,
      timeline: [
        { ts: 1754176200, away_win_pct: 55, home_win_pct: 45 },
        { ts: 1754178000, away_win_pct: 61, home_win_pct: 39 },
      ],
      unavailable_reason: null,
      period_markers: [
        { label: "1", start_ts: 1754176200 },
        { label: "2", start_ts: 1754177100 },
        { label: "3", start_ts: 1754178000 },
      ],
    });
  });

  it("renders Summary with matchup above pitch zone above play feed and linescore atop right rail", async () => {
    const user = userEvent.setup();
    renderCenter(<MlbLiveCenter detail={mlbLiveDetail} />);

    const root = screen.getByTestId("mlb-live-center");
    expect(root).toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-header-banner")).toBeInTheDocument();

    const summary = screen.getByRole("tabpanel", { name: /summary/i });
    const main = within(summary).getByTestId("mlb-summary-main");
    const side = within(summary).getByTestId("mlb-summary-side");
    expect(main.parentElement).toHaveClass("@[648px]/game:grid-cols-2");
    expect(
      main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    const matchup = within(main).getByTestId("mlb-live-matchup");
    const pitchZone = within(main).getByTestId("mlb-pitch-zone");
    const playFeed = within(main).getByTestId("mlb-final-play-feed");
    const linescore = within(side).getByTestId("mlb-final-linescore-card");
    const teamStats = within(side).getByTestId("mlb-final-team-stats");
    const predictions = within(side).getByTestId("mlb-kalshi-prediction");
    const hitChart = within(side).getByTestId("mlb-hit-chart");
    const gameInfo = within(side).getByTestId("mlb-game-info");
    expect(side.firstElementChild).toBe(linescore);
    expect(matchup).toHaveClass("nba-board");
    expect(pitchZone).toHaveClass("nba-board");
    expect(within(side).queryByTestId("mlb-game-flow")).not.toBeInTheDocument();
    expect(
      within(side).getByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();

    expect(
      matchup.compareDocumentPosition(pitchZone) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      pitchZone.compareDocumentPosition(playFeed) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      linescore.compareDocumentPosition(teamStats) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      teamStats.compareDocumentPosition(predictions) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      predictions.compareDocumentPosition(
        screen.getByTestId("mlb-line-tracker"),
      ) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      screen.getByTestId("mlb-line-tracker").compareDocumentPosition(hitChart) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      hitChart.compareDocumentPosition(gameInfo) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    expect(screen.queryByTestId("mlb-box-score")).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /boxscore/i }));

    expect(screen.getByTestId("mlb-box-score")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-box-score-layout")).toHaveClass(
      "grid-cols-2",
      "gap-2",
    );
    expect(screen.queryByTestId("mlb-final-play-feed")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-live-matchup")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-pitch-zone")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-game-flow")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-kalshi-prediction")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-hit-chart")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-game-info")).not.toBeInTheDocument();
  });
});
