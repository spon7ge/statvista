import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { buildScheduledDetail } from "../lib/testFixtures";
import { NbaKalshiPrediction } from "./NbaKalshiPrediction";

const fetchNbaKalshiPrediction = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNbaKalshiPrediction: (...args: unknown[]) =>
      fetchNbaKalshiPrediction(...args),
  };
});

function renderWithClient(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return {
    client,
    ...render(
      <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
    ),
  };
}

function scheduledDetail() {
  return buildScheduledDetail({
    espnEventId: "401910179",
    league: "nba",
    status: "scheduled",
    statusLabel: "7:30 PM ET",
    kickoff: "2026-12-24T00:30:00Z",
    away: {
      id: "10",
      abbrev: "HOU",
      name: "Houston Rockets",
      score: null,
      color: "#CE1141",
      alternateColor: "#000000",
      logoUrl: "https://a.espncdn.com/i/teamlogos/nba/500/hou.png",
      record: "20-10",
      last10: "7-3",
    },
    home: {
      id: "20",
      abbrev: "PHI",
      name: "Philadelphia 76ers",
      score: null,
      color: "#006BB6",
      alternateColor: "#E01234",
      logoUrl: "https://a.espncdn.com/i/teamlogos/nba/500/phi.png",
      record: "16-14",
      last10: "5-5",
    },
  });
}

function predictionPayload(
  overrides: Record<string, unknown> = {},
): Record<string, unknown> {
  const start = 1_766_000_000;
  return {
    espn_event_id: "401910179",
    source_label: "Kalshi",
    kickoff: "2026-12-24T00:30:00Z",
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

function lineXs(testId: string): number[] {
  const line = screen.getByTestId(testId);
  const raw = line.getAttribute("points") ?? "";
  return raw
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((pair) => Number(pair.split(",")[0]));
}

describe("NbaKalshiPrediction", () => {
  beforeEach(() => {
    fetchNbaKalshiPrediction.mockReset();
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 23, 12, 0, 0));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows Predictions, Kalshi, both percents, and Lines as of", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Powered by")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Kalshi" })).toBeInTheDocument();
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText(/Lines as of/)).toBeInTheDocument();
    expect(screen.getByText("Now")).toBeInTheDocument();
    expect(screen.getByTestId("nba-kalshi-prediction").className).toMatch(
      /nba-board/,
    );
    const chart = screen.getByRole("img", { name: "Kalshi predictions chart" });
    expect(chart.getAttribute("viewBox")).toBe("0 0 640 300");
  });

  it("includes the date in Lines as of when as_of is not today", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByText("Lines as of Dec 22, 1:21 PM"),
    ).toBeInTheDocument();
  });

  it("keeps the Predictions heading and shows Loading predictions", () => {
    fetchNbaKalshiPrediction.mockReturnValue(new Promise(() => {}));
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    expect(
      screen.getByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Loading predictions")).toBeInTheDocument();
  });

  it("shows Predictions unavailable for an empty timeline", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(
      predictionPayload({
        as_of: null,
        away_win_pct: null,
        home_win_pct: null,
        timeline: [],
        unavailable_reason: "no_market",
      }),
    );
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Predictions unavailable"),
    ).toBeInTheDocument();
  });

  it("positions points by ts rather than even index spacing", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    await screen.findByTestId("nba-prediction-away-line");
    const xs = lineXs("nba-prediction-away-line");
    expect(xs).toHaveLength(3);
    const firstGap = xs[1]! - xs[0]!;
    const secondGap = xs[2]! - xs[1]!;
    expect(secondGap).toBeGreaterThan(firstGap * 3);
  });

  it("keeps the last good chart if a later query errors", async () => {
    fetchNbaKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const { client } = renderWithClient(
      <NbaKalshiPrediction detail={scheduledDetail()} />,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["nba", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("does not show the previous game's predictions after the event id changes", async () => {
    fetchNbaKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockImplementationOnce(() => new Promise(() => {}));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <NbaKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-badge")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nba/500/hou.png",
    );

    rerender(
      <QueryClientProvider client={client}>
        <NbaKalshiPrediction
          detail={buildScheduledDetail({
            espnEventId: "401910184",
            league: "nba",
            status: "scheduled",
            kickoff: "2026-12-24T03:00:00Z",
            away: {
              id: "7",
              abbrev: "DEN",
              name: "Denver Nuggets",
              score: null,
              color: "#0E2240",
              alternateColor: "#FEC524",
              logoUrl: null,
              record: "18-12",
              last10: "6-4",
            },
            home: {
              id: "13",
              abbrev: "LAL",
              name: "Los Angeles Lakers",
              score: null,
              color: "#552583",
              alternateColor: "#FDB927",
              logoUrl: null,
              record: "17-13",
              last10: "4-6",
            },
          })}
        />
      </QueryClientProvider>,
    );

    expect(screen.queryByText("74%")).not.toBeInTheDocument();
    expect(screen.queryByText("27%")).not.toBeInTheDocument();
    expect(screen.getByText("Loading predictions")).toBeInTheDocument();
    expect(
      screen.queryByTestId("nba-prediction-away-badge"),
    ).not.toBeInTheDocument();
  });

  it("shows y-axis percent labels and team logos", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    expect(await screen.findByText("50%")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-badge")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nba/500/hou.png",
    );
    expect(screen.getByTestId("nba-prediction-home-badge")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nba/500/phi.png",
    );
    expect(screen.queryByText("HOU")).not.toBeInTheDocument();
    expect(screen.queryByText("PHI")).not.toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-dot")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-home-dot")).toBeInTheDocument();
  });

  it("draws prediction lines in the header team colors", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    expect(await screen.findByTestId("nba-prediction-away-line")).toHaveAttribute(
      "stroke",
      "#CE1141",
    );
    expect(screen.getByTestId("nba-prediction-home-line")).toHaveAttribute(
      "stroke",
      "#006BB6",
    );
    expect(screen.getByTestId("nba-prediction-away-line")).toHaveAttribute(
      "stroke-width",
      "3.5",
    );
    expect(screen.getByTestId("nba-prediction-home-line")).toHaveAttribute(
      "stroke-width",
      "3.5",
    );
  });

  it("keeps the last good chart if a later payload has an empty timeline", async () => {
    fetchNbaKalshiPrediction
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
    const { client } = renderWithClient(
      <NbaKalshiPrediction detail={scheduledDetail()} />,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["nba", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-line")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("labels a live Q2 chart with Q1 and Q2 only", async () => {
    const start = 1_766_000_000;
    fetchNbaKalshiPrediction.mockResolvedValue(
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
      <NbaKalshiPrediction detail={{ ...scheduledDetail(), status: "live", statusLabel: "Q2 6:12" }} />,
    );
    expect(await screen.findByText("Q1")).toBeInTheDocument();
    expect(screen.getByText("Q2")).toBeInTheDocument();
    expect(screen.queryByText("Q3")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 22")).not.toBeInTheDocument();
  });

  it("shows the game clock on a live predictions chart", async () => {
    const start = 1_766_000_000;
    fetchNbaKalshiPrediction.mockResolvedValue(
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
      <NbaKalshiPrediction detail={{ ...scheduledDetail(), status: "live", statusLabel: "Q2 6:12" }} />,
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
      screen.queryByTestId("nba-prediction-hover-line"),
    ).not.toBeInTheDocument();

    fireEvent.mouseLeave(chart);
    expect(screen.getByText("Q2 6:12")).toBeInTheDocument();
  });

  it("does not reuse a scheduled 3-day series after the game goes live", async () => {
    const end = 1_766_400_000;
    fetchNbaKalshiPrediction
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
        <NbaKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Dec 22")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <NbaKalshiPrediction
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
    expect(screen.queryByText("Dec 19")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 20")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 21")).not.toBeInTheDocument();
    expect(screen.queryByText("Dec 22")).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("nba-prediction-away-line"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/Loading predictions|Predictions unavailable/),
    ).toBeInTheDocument();
  });

  it("shows Predictions unavailable when live data is empty after tip", async () => {
    const end = 1_766_400_000;
    fetchNbaKalshiPrediction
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
        <NbaKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Dec 22")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <NbaKalshiPrediction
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
    expect(screen.queryByText("Dec 22")).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("nba-prediction-away-line"),
    ).not.toBeInTheDocument();
  });

  it("keeps the Q1 label when the first candle lands after tip", async () => {
    const start = 1_766_000_000;
    fetchNbaKalshiPrediction.mockResolvedValue(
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
      <NbaKalshiPrediction detail={{ ...scheduledDetail(), status: "live", statusLabel: "Q2 6:12" }} />,
    );
    expect(await screen.findByText("Q1")).toBeInTheDocument();
    expect(screen.getByText("Q2")).toBeInTheDocument();
  });

  it("keeps the last live chart if the first halftime poll fails", async () => {
    fetchNbaKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <NbaKalshiPrediction
          detail={{
            ...scheduledDetail(),
            status: "live",
            statusLabel: "Q2 6:12",
          }}
        />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <NbaKalshiPrediction
          detail={{
            ...scheduledDetail(),
            status: "halftime",
            statusLabel: "Halftime",
          }}
        />
      </QueryClientProvider>,
    );

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-line")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["nba", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("nba-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("shows the hovered point's probabilities and time", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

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
    expect(screen.getByTestId("nba-prediction-hover-line")).toBeInTheDocument();

    fireEvent.mouseLeave(chart);

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText("Now")).toBeInTheDocument();
    expect(
      screen.queryByTestId("nba-prediction-hover-line"),
    ).not.toBeInTheDocument();
  });

  it("lets keyboard users inspect an earlier predictions point", async () => {
    fetchNbaKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NbaKalshiPrediction detail={scheduledDetail()} />);

    const slider = await screen.findByRole("slider", {
      name: "Predictions timeline",
    });
    fireEvent.change(slider, { target: { value: "0" } });

    expect(screen.getByText("70%")).toBeInTheDocument();
    expect(screen.getByText("31%")).toBeInTheDocument();
    expect(screen.getByText("Dec 17, 11:33 AM")).toBeInTheDocument();
  });
});
