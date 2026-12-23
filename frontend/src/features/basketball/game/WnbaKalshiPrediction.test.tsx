import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { buildScheduledDetail } from "../lib/testFixtures";
import { WnbaKalshiPrediction } from "./WnbaKalshiPrediction";

const fetchWnbaKalshiPrediction = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchWnbaKalshiPrediction: (...args: unknown[]) =>
      fetchWnbaKalshiPrediction(...args),
  };
});

function renderWithClient(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
  );
}

function scheduledDetail() {
  return buildScheduledDetail({
    espnEventId: "401857099",
    kickoff: "2026-07-30T23:00:00Z",
    away: {
      id: "10",
      abbrev: "MIN",
      name: "Minnesota Lynx",
      score: null,
      color: "#236192",
      logoUrl: "https://a.espncdn.com/i/teamlogos/wnba/500/min.png",
      record: "22-8",
      last10: "7-3",
    },
    home: {
      id: "20",
      abbrev: "TOR",
      name: "Toronto Tempo",
      score: null,
      color: "#B4975A",
      logoUrl: "https://a.espncdn.com/i/teamlogos/wnba/500/tor.png",
      record: "15-14",
      last10: "4-6",
    },
  });
}

function predictionPayload(
  overrides: Record<string, unknown> = {},
): Record<string, unknown> {
  const start = 1_753_900_000;
  return {
    espn_event_id: "401857099",
    source_label: "Kalshi",
    kickoff: "2026-07-30T23:00:00Z",
    as_of: new Date(2026, 6, 29, 13, 21, 0).toISOString(),
    away_win_pct: 74.4,
    home_win_pct: 26.6,
    timeline: [
      { ts: start, away_win_pct: 70, home_win_pct: 31 },
      { ts: start + 10 * 60, away_win_pct: 72, home_win_pct: 29 },
      { ts: start + 60 * 60, away_win_pct: 74.4, home_win_pct: 26.6 },
    ],
    unavailable_reason: null,
    ...overrides,
  };
}

describe("WnbaKalshiPrediction", () => {
  beforeEach(() => {
    fetchWnbaKalshiPrediction.mockReset();
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 6, 30, 12, 0, 0));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows Predictions, Kalshi, both percents, and Lines as of", async () => {
    fetchWnbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<WnbaKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Powered by")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Kalshi" })).toBeInTheDocument();
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Jul 29, 1:21 PM")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-kalshi-prediction").className).toMatch(
      /nba-board/,
    );
    expect(screen.getByTestId("wnba-prediction-away-line")).toHaveAttribute(
      "stroke-width",
      "3.5",
    );
  });

  it("shows Predictions unavailable for an empty timeline", async () => {
    fetchWnbaKalshiPrediction.mockResolvedValue(
      predictionPayload({
        as_of: null,
        away_win_pct: null,
        home_win_pct: null,
        timeline: [],
        unavailable_reason: "no_market",
      }),
    );
    renderWithClient(<WnbaKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Predictions unavailable"),
    ).toBeInTheDocument();
  });
});
