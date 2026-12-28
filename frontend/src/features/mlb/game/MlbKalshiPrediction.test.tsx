import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mlbScheduledDetail } from "../lib/testFixtures";
import { MlbKalshiPrediction } from "./MlbKalshiPrediction";

const fetchMlbKalshiPrediction = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchMlbKalshiPrediction: (...args: unknown[]) =>
      fetchMlbKalshiPrediction(...args),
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

function predictionPayload(
  overrides: Record<string, unknown> = {},
): Record<string, unknown> {
  const start = 1_766_000_000;
  return {
    mlb_game_pk: mlbScheduledDetail.mlbGamePk,
    source_label: "Kalshi",
    kickoff: mlbScheduledDetail.startTime,
    as_of: new Date(2026, 11, 22, 13, 21, 0).toISOString(),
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

describe("MlbKalshiPrediction", () => {
  beforeEach(() => {
    fetchMlbKalshiPrediction.mockReset();
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 23, 12, 0, 0));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("labels a live second-inning chart with 1 and 2 only", async () => {
    const start = 1_766_000_000;
    fetchMlbKalshiPrediction.mockResolvedValue(
      predictionPayload({
        mlb_game_pk: "824971",
        timeline: [
          { ts: start, away_win_pct: 55, home_win_pct: 46 },
          { ts: start + 1800, away_win_pct: 61, home_win_pct: 40 },
        ],
        period_markers: [
          { label: "1", start_ts: start },
          { label: "2", start_ts: start + 1500 },
        ],
      }),
    );
    renderWithClient(
      <MlbKalshiPrediction
        detail={{
          ...mlbScheduledDetail,
          mlbGamePk: "824971",
          status: "live",
          statusLabel: "Top 2nd",
        }}
      />,
    );
    expect(await screen.findByText("1")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.queryByText("3")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 17")).not.toBeInTheDocument();
  });

  it("shows the inning on a live predictions chart", async () => {
    const start = 1_766_000_000;
    fetchMlbKalshiPrediction.mockResolvedValue(
      predictionPayload({
        mlb_game_pk: "824971",
        timeline: [
          { ts: start, away_win_pct: 55, home_win_pct: 46, clock: "Top 1" },
          { ts: start + 1800, away_win_pct: 61, home_win_pct: 40, clock: "Top 2" },
        ],
        period_markers: [
          { label: "1", start_ts: start },
          { label: "2", start_ts: start + 1500 },
        ],
      }),
    );
    renderWithClient(
      <MlbKalshiPrediction
        detail={{
          ...mlbScheduledDetail,
          mlbGamePk: "824971",
          status: "live",
          statusLabel: "Top 2nd",
        }}
      />,
    );
    expect(await screen.findByText("Top 2")).toBeInTheDocument();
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

    expect(screen.getByText("Top 1")).toBeInTheDocument();
    expect(screen.getByText("55%")).toBeInTheDocument();
    expect(screen.getByText("46%")).toBeInTheDocument();
    expect(
      screen.queryByTestId("mlb-prediction-hover-line"),
    ).not.toBeInTheDocument();

    fireEvent.mouseLeave(chart);
    expect(screen.getByText("Top 2")).toBeInTheDocument();
  });

  it("does not reuse a scheduled 3-day series after first pitch", async () => {
    const end = 1_766_400_000;
    fetchMlbKalshiPrediction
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
        <MlbKalshiPrediction detail={mlbScheduledDetail} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Dec 22")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <MlbKalshiPrediction
          detail={{
            ...mlbScheduledDetail,
            status: "live",
            statusLabel: "Top 1st",
          }}
        />
      </QueryClientProvider>,
    );

    expect(screen.queryByText("74%")).not.toBeInTheDocument();
    expect(screen.queryByText("27%")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 19")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 20")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 21")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 22")).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("mlb-prediction-away-line"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/Loading predictions|Predictions unavailable/),
    ).toBeInTheDocument();
  });

  it("shows Predictions unavailable when live data is empty after first pitch", async () => {
    const end = 1_766_400_000;
    fetchMlbKalshiPrediction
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
        <MlbKalshiPrediction detail={mlbScheduledDetail} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Dec 22")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <MlbKalshiPrediction
          detail={{
            ...mlbScheduledDetail,
            status: "live",
            statusLabel: "Top 1st",
          }}
        />
      </QueryClientProvider>,
    );

    expect(
      await screen.findByText("Predictions unavailable"),
    ).toBeInTheDocument();
    expect(screen.queryByText("74%")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 22")).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("mlb-prediction-away-line"),
    ).not.toBeInTheDocument();
  });

  it("keeps the first-inning label when the first candle lands after first pitch", async () => {
    const start = 1_766_000_000;
    fetchMlbKalshiPrediction.mockResolvedValue(
      predictionPayload({
        mlb_game_pk: "824971",
        timeline: [
          { ts: start, away_win_pct: 55, home_win_pct: 46 },
          { ts: start + 1800, away_win_pct: 61, home_win_pct: 40 },
        ],
        period_markers: [
          { label: "1", start_ts: start - 17 },
          { label: "2", start_ts: start + 1500 },
        ],
      }),
    );
    renderWithClient(
      <MlbKalshiPrediction
        detail={{
          ...mlbScheduledDetail,
          mlbGamePk: "824971",
          status: "live",
          statusLabel: "Top 2nd",
        }}
      />,
    );
    expect(await screen.findByText("1")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
  });

  it("shows Predictions, Kalshi, both percents, and Lines as of", async () => {
    fetchMlbKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<MlbKalshiPrediction detail={mlbScheduledDetail} />);

    expect(
      await screen.findByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Powered by")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Kalshi" })).toBeInTheDocument();
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
  });

  it("keeps the last good chart if a later query errors", async () => {
    fetchMlbKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <MlbKalshiPrediction detail={mlbScheduledDetail} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["mlb", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchMlbKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("keeps the last good chart if a later payload has an empty timeline", async () => {
    fetchMlbKalshiPrediction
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
        <MlbKalshiPrediction detail={mlbScheduledDetail} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["mlb", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchMlbKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-prediction-away-line")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("keeps the last live chart if the first halftime poll fails", async () => {
    fetchMlbKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <MlbKalshiPrediction
          detail={{
            ...mlbScheduledDetail,
            status: "live",
            statusLabel: "Top 2nd",
          }}
        />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <MlbKalshiPrediction
          detail={{
            ...mlbScheduledDetail,
            status: "halftime",
            statusLabel: "Middle 2nd",
          }}
        />
      </QueryClientProvider>,
    );

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-prediction-away-line")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["mlb", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchMlbKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("shows the hovered point's probabilities and time", async () => {
    fetchMlbKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<MlbKalshiPrediction detail={mlbScheduledDetail} />);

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
    expect(screen.getByText("Dec 17, 11:33 AM")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-prediction-hover-line")).toBeInTheDocument();

    fireEvent.mouseLeave(chart);

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText("Now")).toBeInTheDocument();
    expect(
      screen.queryByTestId("mlb-prediction-hover-line"),
    ).not.toBeInTheDocument();
  });

  it("lets keyboard users inspect an earlier predictions point", async () => {
    fetchMlbKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<MlbKalshiPrediction detail={mlbScheduledDetail} />);

    const slider = await screen.findByRole("slider", {
      name: "Predictions timeline",
    });
    fireEvent.change(slider, { target: { value: "0" } });

    expect(screen.getByText("70%")).toBeInTheDocument();
    expect(screen.getByText("31%")).toBeInTheDocument();
    expect(screen.getByText("Dec 17, 11:33 AM")).toBeInTheDocument();
  });
});
