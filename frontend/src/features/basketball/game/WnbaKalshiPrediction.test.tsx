import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
    period_markers: [],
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

  it("labels a live Q2 chart with Q1 and Q2 only", async () => {
    const start = 1_753_900_000;
    fetchWnbaKalshiPrediction.mockResolvedValue(
      predictionPayload({
        timeline: [
          { ts: start, away_win_pct: 55, home_win_pct: 46 },
          { ts: start + 1800, away_win_pct: 61, home_win_pct: 40 },
        ],
        period_markers: [
          { label: "Q1", start_ts: start },
          { label: "Q2", start_ts: start + 1500 },
        ],
      }),
    );
    renderWithClient(
      <WnbaKalshiPrediction
        detail={{
          ...scheduledDetail(),
          status: "live",
          statusLabel: "Q2 6:12",
        }}
      />,
    );
    expect(await screen.findByText("Q1")).toBeInTheDocument();
    expect(screen.getByText("Q2")).toBeInTheDocument();
    expect(screen.queryByText("Q3")).not.toBeInTheDocument();
    expect(screen.queryByText("Jul 30")).not.toBeInTheDocument();
  });

  it("shows the game clock on a live predictions chart", async () => {
    const start = 1_753_900_000;
    fetchWnbaKalshiPrediction.mockResolvedValue(
      predictionPayload({
        timeline: [
          { ts: start, away_win_pct: 55, home_win_pct: 46, clock: "Q1 11:40" },
          { ts: start + 1800, away_win_pct: 61, home_win_pct: 40, clock: "Q2 6:12" },
        ],
        period_markers: [
          { label: "Q1", start_ts: start },
          { label: "Q2", start_ts: start + 1500 },
        ],
      }),
    );
    renderWithClient(
      <WnbaKalshiPrediction
        detail={{
          ...scheduledDetail(),
          status: "live",
          statusLabel: "Q2 6:12",
        }}
      />,
    );
    expect(await screen.findByText("Q2 6:12")).toBeInTheDocument();
    expect(screen.queryByText("Now")).not.toBeInTheDocument();
    const chart = screen.getByRole("img", { name: "Kalshi predictions chart" });
    chart.getBoundingClientRect = () =>
      ({
        left: 0,
        top: 0,
        width: 640,
        height: 300,
        right: 640,
        bottom: 300,
        x: 0,
        y: 0,
        toJSON: () => ({}),
      }) as DOMRect;

    fireEvent.mouseMove(chart, { clientX: 78, clientY: 80 });

    expect(screen.getByText("Q1 11:40")).toBeInTheDocument();
    expect(screen.getByText("55%")).toBeInTheDocument();
    expect(screen.getByText("46%")).toBeInTheDocument();
    expect(
      screen.queryByTestId("wnba-prediction-hover-line"),
    ).not.toBeInTheDocument();

    fireEvent.mouseLeave(chart);
    expect(screen.getByText("Q2 6:12")).toBeInTheDocument();
  });

  it("does not reuse a scheduled 3-day series after the game goes live", async () => {
    const end = 1_753_900_000;
    fetchWnbaKalshiPrediction
      .mockResolvedValueOnce(
        predictionPayload({
          timeline: [
            { ts: end - 3 * 24 * 60 * 60, away_win_pct: 60, home_win_pct: 41 },
            { ts: end - 2 * 24 * 60 * 60, away_win_pct: 70, home_win_pct: 31 },
            { ts: end - 1 * 24 * 60 * 60, away_win_pct: 72, home_win_pct: 29 },
            { ts: end, away_win_pct: 74.4, home_win_pct: 26.6 },
          ],
        }),
      )
      .mockImplementationOnce(() => new Promise(() => {}));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Jul 30")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction
          detail={{
            ...scheduledDetail(),
            status: "live",
            statusLabel: "Q1 10:00",
          }}
        />
      </QueryClientProvider>,
    );

    expect(screen.queryByText("74%")).not.toBeInTheDocument();
    expect(screen.queryByText("27%")).not.toBeInTheDocument();
    expect(screen.queryByText("Jul 27")).not.toBeInTheDocument();
    expect(screen.queryByText("Jul 28")).not.toBeInTheDocument();
    expect(screen.queryByText("Jul 29")).not.toBeInTheDocument();
    expect(screen.queryByText("Jul 30")).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("wnba-prediction-away-line"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/Loading predictions|Predictions unavailable/),
    ).toBeInTheDocument();
  });

  it("shows Predictions unavailable when live data is empty after tip", async () => {
    const end = 1_753_900_000;
    fetchWnbaKalshiPrediction
      .mockResolvedValueOnce(
        predictionPayload({
          timeline: [
            { ts: end - 3 * 24 * 60 * 60, away_win_pct: 60, home_win_pct: 41 },
            { ts: end - 2 * 24 * 60 * 60, away_win_pct: 70, home_win_pct: 31 },
            { ts: end - 1 * 24 * 60 * 60, away_win_pct: 72, home_win_pct: 29 },
            { ts: end, away_win_pct: 74.4, home_win_pct: 26.6 },
          ],
        }),
      )
      .mockResolvedValueOnce(
        predictionPayload({
          as_of: null,
          away_win_pct: null,
          home_win_pct: null,
          timeline: [],
          unavailable_reason: "no_prices",
        }),
      );
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Jul 30")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction
          detail={{
            ...scheduledDetail(),
            status: "live",
            statusLabel: "Q1 10:00",
          }}
        />
      </QueryClientProvider>,
    );

    expect(
      await screen.findByText("Predictions unavailable"),
    ).toBeInTheDocument();
    expect(screen.queryByText("74%")).not.toBeInTheDocument();
    expect(screen.queryByText("Jul 30")).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("wnba-prediction-away-line"),
    ).not.toBeInTheDocument();
  });

  it("keeps the Q1 label when the first candle lands after tip", async () => {
    const start = 1_753_900_000;
    fetchWnbaKalshiPrediction.mockResolvedValue(
      predictionPayload({
        timeline: [
          { ts: start, away_win_pct: 55, home_win_pct: 46 },
          { ts: start + 1800, away_win_pct: 61, home_win_pct: 40 },
        ],
        period_markers: [
          { label: "Q1", start_ts: start - 17 },
          { label: "Q2", start_ts: start + 1500 },
        ],
      }),
    );
    renderWithClient(
      <WnbaKalshiPrediction
        detail={{
          ...scheduledDetail(),
          status: "live",
          statusLabel: "Q2 6:12",
        }}
      />,
    );
    expect(await screen.findByText("Q1")).toBeInTheDocument();
    expect(screen.getByText("Q2")).toBeInTheDocument();
  });

  it("keeps the last good chart if a later query errors", async () => {
    fetchWnbaKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Jul 29, 1:21 PM")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["wnba", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchWnbaKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Jul 29, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("keeps the last good chart if a later payload has an empty timeline", async () => {
    fetchWnbaKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockResolvedValueOnce(
        predictionPayload({
          as_of: null,
          away_win_pct: null,
          home_win_pct: null,
          timeline: [],
          unavailable_reason: "kalshi_error",
        }),
      );
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["wnba", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchWnbaKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-prediction-away-line")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("keeps the last live chart if the first halftime poll fails", async () => {
    fetchWnbaKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction
          detail={{
            ...scheduledDetail(),
            status: "live",
            statusLabel: "Q2 6:12",
          }}
        />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Jul 29, 1:21 PM")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <WnbaKalshiPrediction
          detail={{
            ...scheduledDetail(),
            status: "halftime",
            statusLabel: "Halftime",
          }}
        />
      </QueryClientProvider>,
    );

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-prediction-away-line")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["wnba", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchWnbaKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Jul 29, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("shows the hovered point's probabilities and time", async () => {
    fetchWnbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<WnbaKalshiPrediction detail={scheduledDetail()} />);

    const chart = await screen.findByRole("img", {
      name: "Kalshi predictions chart",
    });
    chart.getBoundingClientRect = () =>
      ({
        left: 0,
        top: 0,
        width: 640,
        height: 300,
        right: 640,
        bottom: 300,
        x: 0,
        y: 0,
        toJSON: () => ({}),
      }) as DOMRect;

    fireEvent.mouseMove(chart, { clientX: 78, clientY: 80 });

    expect(screen.getByText("70%")).toBeInTheDocument();
    expect(screen.getByText("31%")).toBeInTheDocument();
    expect(screen.queryByText("74%")).not.toBeInTheDocument();
    expect(screen.queryByText("Now")).not.toBeInTheDocument();
    expect(screen.getByText("Jul 30, 11:26 AM")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-prediction-hover-line")).toBeInTheDocument();

    fireEvent.mouseLeave(chart);

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText("Now")).toBeInTheDocument();
    expect(
      screen.queryByTestId("wnba-prediction-hover-line"),
    ).not.toBeInTheDocument();
  });

  it("lets keyboard users inspect an earlier predictions point", async () => {
    fetchWnbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<WnbaKalshiPrediction detail={scheduledDetail()} />);

    const slider = await screen.findByRole("slider", {
      name: "Predictions timeline",
    });
    fireEvent.change(slider, { target: { value: "0" } });

    expect(screen.getByText("70%")).toBeInTheDocument();
    expect(screen.getByText("31%")).toBeInTheDocument();
    expect(screen.getByText("Jul 30, 11:26 AM")).toBeInTheDocument();
  });
});
