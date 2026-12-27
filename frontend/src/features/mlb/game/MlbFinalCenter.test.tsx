import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MlbFinalCenter } from "./MlbFinalCenter";
import { mlbFinalDetail } from "../lib/testFixtures";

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

describe("MlbFinalCenter", () => {
  beforeEach(() => {
    fetchMlbKalshiPrediction.mockReset();
    fetchMlbKalshiPrediction.mockResolvedValue({
      mlb_game_pk: mlbFinalDetail.mlbGamePk,
      source_label: "Kalshi",
      kickoff: mlbFinalDetail.startTime,
      as_of: "2026-08-03T02:10:00Z",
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

  it("renders Summary with charts under team stats; hides charts on Boxscore", async () => {
    const user = userEvent.setup();
    renderCenter(<MlbFinalCenter detail={mlbFinalDetail} />);
    const root = screen.getByTestId("mlb-final-center");
    expect(root).toBeInTheDocument();

    expect(screen.getByTestId("mlb-game-header-banner")).toBeInTheDocument();
    expect(
      screen.getByRole("tablist", { name: /game details/i }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("tablist")).toHaveLength(1);
    expect(screen.getByTestId("mlb-final-play-feed")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-final-team-stats")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-kalshi-prediction")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Predictions" })).toBeInTheDocument();
    expect(screen.queryByTestId("mlb-game-flow")).not.toBeInTheDocument();
    expect(screen.getByTestId("mlb-hit-chart")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-info")).toBeInTheDocument();
    expect(screen.queryByTestId("mlb-box-score")).not.toBeInTheDocument();

    const summary = screen.getByRole("tabpanel", {
      name: /summary/i,
    });
    expect(summary).toHaveClass("@[648px]/game:columns-2");
    const teamStats = within(summary).getByTestId("mlb-final-team-stats");
    const predictions = within(summary).getByTestId("mlb-kalshi-prediction");
    const hitChart = within(summary).getByTestId("mlb-hit-chart");
    const gameInfo = within(summary).getByTestId("mlb-game-info");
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

    await user.click(screen.getByRole("tab", { name: /boxscore/i }));

    expect(screen.getByTestId("mlb-box-score")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-box-score-layout")).toHaveClass(
      "grid-cols-2",
      "gap-2",
    );
    expect(screen.queryByTestId("mlb-final-play-feed")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-game-flow")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-kalshi-prediction")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-hit-chart")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-game-info")).not.toBeInTheDocument();
  });

  it("renders Player of the Game above play feed when present", () => {
    renderCenter(
      <MlbFinalCenter
        detail={{
          ...mlbFinalDetail,
          playerOfTheGame: {
            playerId: "592450",
            fullName: "Aaron Judge",
            lastName: "Judge",
            teamAbbrev: "NYY",
            headshotUrl: "https://example.test/judge.png",
            stats: [{ label: null, value: "3-4 · 2 HR · 5 RBI" }],
            source: "mlb_player_of_the_game",
          },
        }}
      />,
    );

    const potg = screen.getByTestId("mlb-player-of-the-game");
    const playFeed = screen.getByTestId("mlb-final-play-feed");
    expect(
      potg.compareDocumentPosition(playFeed) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });
});
