import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflKalshiPrediction } from "./NflKalshiPrediction";

const fetchNflKalshiPrediction = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNflKalshiPrediction: (...args: unknown[]) =>
      fetchNflKalshiPrediction(...args),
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
  return buildNflGameDetailFixture({
    espnEventId: "401873140",
    status: "scheduled",
    statusLabel: "8:15 PM ET",
    kickoff: "2026-12-25T01:15:00Z",
    away: {
      id: "34",
      abbrev: "HOU",
      name: "Houston Texans",
      score: null,
      color: "#021018",
      alternateColor: "#eb0028",
      logoUrl: "https://a.espncdn.com/i/teamlogos/nfl/500/hou.png",
      record: "5-9",
      last5: "2-3",
    },
    home: {
      id: "21",
      abbrev: "PHI",
      name: "Philadelphia Eagles",
      score: null,
      color: "#06424d",
      alternateColor: "#000000",
      logoUrl: "https://a.espncdn.com/i/teamlogos/nfl/500/phi.png",
      record: "4-10",
      last5: "2-3",
    },
  });
}

function predictionPayload(
  overrides: Record<string, unknown> = {},
): Record<string, unknown> {
  const start = 1_766_000_000;
  return {
    espn_event_id: "401873140",
    source_label: "Kalshi",
    kickoff: "2026-12-25T01:15:00Z",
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

describe("NflKalshiPrediction", () => {
  beforeEach(() => {
    fetchNflKalshiPrediction.mockReset();
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 23, 12, 0, 0));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows Predictions, Kalshi, both percents, and Lines as of", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Powered by")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Kalshi" })).toBeInTheDocument();
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText("74%").className).toMatch(/text-\[22px\]/);
    expect(screen.getByText("27%").className).toMatch(/text-\[22px\]/);
    expect(screen.getByText(/Lines as of/)).toBeInTheDocument();
    expect(screen.getByText("Now")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-kalshi-prediction").className).not.toMatch(
      /column-span:all/,
    );
    const chart = screen.getByRole("img", { name: "Kalshi predictions chart" });
    expect(chart.getAttribute("viewBox")).toBe("0 0 640 300");
    expect(chart.getAttribute("class") ?? "").toMatch(/h-\[200px\]/);
    expect(screen.getByText("50%").getAttribute("style") ?? "").toMatch(
      /font-size:\s*12\.5px/,
    );
    expect(screen.getByText("Dec 17").getAttribute("style") ?? "").toMatch(
      /font-size:\s*12\.5px/,
    );
  });

  it("includes the date in Lines as of when as_of is not today", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByText("Lines as of Dec 22, 1:21 PM"),
    ).toBeInTheDocument();
  });

  it("keeps the Predictions heading and shows Loading predictions", () => {
    fetchNflKalshiPrediction.mockReturnValue(new Promise(() => {}));
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    expect(
      screen.getByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Loading predictions")).toBeInTheDocument();
  });

  it("shows Predictions unavailable for an empty timeline", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(
      predictionPayload({
        as_of: null,
        away_win_pct: null,
        home_win_pct: null,
        timeline: [],
        unavailable_reason: "no_market",
      }),
    );
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    expect(
      await screen.findByRole("heading", { name: "Predictions" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Predictions unavailable"),
    ).toBeInTheDocument();
  });

  it("positions points by ts rather than even index spacing", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    await screen.findByTestId("nfl-prediction-away-line");
    const xs = lineXs("nfl-prediction-away-line");
    expect(xs).toHaveLength(3);
    const firstGap = xs[1]! - xs[0]!;
    const secondGap = xs[2]! - xs[1]!;
    expect(secondGap).toBeGreaterThan(firstGap * 3);
  });

  it("keeps the last good chart if a later query errors", async () => {
    fetchNflKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const { client } = renderWithClient(
      <NflKalshiPrediction detail={scheduledDetail()} />,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["nfl", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchNflKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("does not show the previous game's predictions after the event id changes", async () => {
    fetchNflKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockImplementationOnce(() => new Promise(() => {}));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <NflKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-badge")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nfl/500/hou.png",
    );

    rerender(
      <QueryClientProvider client={client}>
        <NflKalshiPrediction
          detail={buildNflGameDetailFixture({
            espnEventId: "401873999",
            status: "scheduled",
            kickoff: "2026-12-26T01:15:00Z",
            away: {
              id: "17",
              abbrev: "NE",
              name: "New England Patriots",
              score: null,
              color: "#002a5c",
              alternateColor: null,
              logoUrl: null,
              record: "7-6",
              last5: null,
            },
            home: {
              id: "12",
              abbrev: "KC",
              name: "Kansas City Chiefs",
              score: null,
              color: "#e31837",
              alternateColor: null,
              logoUrl: null,
              record: "9-4",
              last5: null,
            },
          })}
        />
      </QueryClientProvider>,
    );

    expect(screen.queryByText("74%")).not.toBeInTheDocument();
    expect(screen.queryByText("27%")).not.toBeInTheDocument();
    expect(screen.getByText("Loading predictions")).toBeInTheDocument();
    expect(
      screen.queryByTestId("nfl-prediction-away-badge"),
    ).not.toBeInTheDocument();
  });

  it("plots only the last 3 days of the series", async () => {
    const end = 1_766_400_000;
    fetchNflKalshiPrediction.mockResolvedValue(
      predictionPayload({
        timeline: [
          { ts: end - 5 * 24 * 60 * 60, away_win_pct: 60, home_win_pct: 41 },
          { ts: end - 4 * 24 * 60 * 60, away_win_pct: 62, home_win_pct: 39 },
          { ts: end - 2 * 24 * 60 * 60, away_win_pct: 70, home_win_pct: 31 },
          { ts: end - 1 * 24 * 60 * 60, away_win_pct: 72, home_win_pct: 29 },
          { ts: end, away_win_pct: 74.4, home_win_pct: 26.6 },
        ],
      }),
    );
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    await screen.findByTestId("nfl-prediction-away-line");
    expect(lineXs("nfl-prediction-away-line")).toHaveLength(4);
    expect(screen.queryByText("Dec 17")).not.toBeInTheDocument();
  });

  it("keeps the y-axis close to a 75/25 series", async () => {
    const end = 1_798_018_080;
    fetchNflKalshiPrediction.mockResolvedValue(
      predictionPayload({
        timeline: [
          { ts: end - 2 * 24 * 60 * 60, away_win_pct: 78, home_win_pct: 22 },
          { ts: end, away_win_pct: 76, home_win_pct: 25 },
        ],
      }),
    );
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    expect(await screen.findByText("80%")).toBeInTheDocument();
    expect(screen.getByText("20%")).toBeInTheDocument();
    expect(screen.queryByText("95%")).not.toBeInTheDocument();
    expect(screen.queryByText("5%")).not.toBeInTheDocument();
  });

  it("shows y-axis percent labels and team logos", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    expect(await screen.findByText("50%")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-badge")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nfl/500/hou.png",
    );
    expect(screen.getByTestId("nfl-prediction-home-badge")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nfl/500/phi.png",
    );
    expect(screen.queryByText("HOU")).not.toBeInTheDocument();
    expect(screen.queryByText("PHI")).not.toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-dot")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-home-dot")).toBeInTheDocument();
  });

  it("draws prediction lines in the header team colors", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    expect(await screen.findByTestId("nfl-prediction-away-line")).toHaveAttribute(
      "stroke",
      "#021018",
    );
    expect(screen.getByTestId("nfl-prediction-home-line")).toHaveAttribute(
      "stroke",
      "#06424d",
    );
    expect(screen.getByTestId("nfl-prediction-away-line")).toHaveAttribute(
      "stroke-width",
      "3.5",
    );
    expect(screen.getByTestId("nfl-prediction-home-line")).toHaveAttribute(
      "stroke-width",
      "3.5",
    );
  });

  it("keeps the last good chart if a later payload has an empty timeline", async () => {
    fetchNflKalshiPrediction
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
      <NflKalshiPrediction detail={scheduledDetail()} />,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["nfl", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchNflKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("labels a live Q2 chart with Q1 and Q2 only", async () => {
    const start = 1_766_000_000;
    fetchNflKalshiPrediction.mockResolvedValue(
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
      <NflKalshiPrediction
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
    expect(screen.queryByText("Dec 17")).not.toBeInTheDocument();
  });

  it("shows the game clock on a live predictions chart", async () => {
    const start = 1_766_000_000;
    fetchNflKalshiPrediction.mockResolvedValue(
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
      <NflKalshiPrediction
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
      screen.queryByTestId("nfl-prediction-hover-line"),
    ).not.toBeInTheDocument();

    fireEvent.mouseLeave(chart);
    expect(screen.getByText("Q2 6:12")).toBeInTheDocument();
  });

  it("does not reuse a scheduled 3-day series after the game goes live", async () => {
    const end = 1_766_400_000;
    fetchNflKalshiPrediction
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
        <NflKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Dec 22")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <NflKalshiPrediction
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
      screen.queryByTestId("nfl-prediction-away-line"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/Loading predictions|Predictions unavailable/),
    ).toBeInTheDocument();
  });

  it("shows Predictions unavailable when live data is empty after tip", async () => {
    const end = 1_766_400_000;
    fetchNflKalshiPrediction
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
        <NflKalshiPrediction detail={scheduledDetail()} />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("74%")).toBeInTheDocument();
    expect(screen.getByText("Dec 22")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <NflKalshiPrediction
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
      screen.queryByTestId("nfl-prediction-away-line"),
    ).not.toBeInTheDocument();
  });

  it("keeps the Q1 label when the first candle lands after tip", async () => {
    const start = 1_766_000_000;
    fetchNflKalshiPrediction.mockResolvedValue(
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
      <NflKalshiPrediction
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

  it("keeps the last live chart if the first halftime poll fails", async () => {
    fetchNflKalshiPrediction
      .mockResolvedValueOnce(predictionPayload())
      .mockRejectedValueOnce(new Error("poll failed"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <NflKalshiPrediction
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
    expect(screen.getByTestId("nfl-prediction-away-line")).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <NflKalshiPrediction
          detail={{
            ...scheduledDetail(),
            status: "halftime",
            statusLabel: "Halftime",
          }}
        />
      </QueryClientProvider>,
    );

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-line")).toBeInTheDocument();

    await client.refetchQueries({ queryKey: ["nfl", "kalshi-prediction"] });

    await waitFor(() => {
      expect(fetchNflKalshiPrediction).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-prediction-away-line")).toBeInTheDocument();
    expect(screen.getByText("Lines as of Dec 22, 1:21 PM")).toBeInTheDocument();
    expect(screen.queryByText("Predictions unavailable")).not.toBeInTheDocument();
  });

  it("shows the hovered point's probabilities and time", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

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
    expect(screen.getByTestId("nfl-prediction-hover-line")).toBeInTheDocument();

    fireEvent.mouseLeave(chart);

    expect(screen.getByText("74%")).toBeInTheDocument();
    expect(screen.getByText("27%")).toBeInTheDocument();
    expect(screen.getByText("Now")).toBeInTheDocument();
    expect(
      screen.queryByTestId("nfl-prediction-hover-line"),
    ).not.toBeInTheDocument();
  });

  it("lets keyboard users inspect an earlier predictions point", async () => {
    fetchNflKalshiPrediction.mockResolvedValue(predictionPayload());
    renderWithClient(<NflKalshiPrediction detail={scheduledDetail()} />);

    const slider = await screen.findByRole("slider", {
      name: "Predictions timeline",
    });
    fireEvent.change(slider, { target: { value: "0" } });

    expect(screen.getByText("70%")).toBeInTheDocument();
    expect(screen.getByText("31%")).toBeInTheDocument();
    expect(screen.getByText("Dec 17, 11:33 AM")).toBeInTheDocument();
  });
});
