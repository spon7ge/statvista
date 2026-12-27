import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { GameDetailPage } from "./GameDetailPage";

function renderGameDetail(espnEventId: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/games/${espnEventId}`]}>
        <Routes>
          <Route path="/games/:espnEventId" element={<GameDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function previewFields() {
  return {
    matchup_prediction: {
      away_win_pct: 67,
      home_win_pct: 33,
      source_label: "ESPN game projection",
    },
    projected_starters: {
      note: "from each team's last game",
      away: [{ jersey: "1", name: "Natasha Howard", position: "F" }],
      home: [{ jersey: "10", name: "Maria Conde", position: "F" }],
    },
    season_leaders: {
      away: [
        { stat: "points" as const, label: "Points", name: "Player A", value: "20.1" },
      ],
      home: [
        { stat: "points" as const, label: "Points", name: "Player B", value: "18.5" },
      ],
    },
    injuries: null,
    box_score: null,
  };
}

function baseGameDetail(overrides: Record<string, unknown> = {}) {
  return {
    espn_event_id: "401857099",
    league: "wnba",
    status: "scheduled",
    status_label: "Sun, July 30 at 7:00 PM EDT",
    venue: "Scotiabank Arena",
    away: {
      id: "129153",
      abbrev: "MIN",
      name: "Minnesota Lynx",
      score: null,
      color: "#266092",
      logo_url: null,
    },
    home: {
      id: "21",
      abbrev: "TOR",
      name: "Toronto Tempo",
      score: null,
      color: "#CE1141",
      logo_url: null,
    },
    fg_made: 0,
    fg_attempted: 0,
    latest_play: null,
    shots: [],
    plays: [],
    win_probability: null,
    ...previewFields(),
    fetched_at: "",
    ...overrides,
  };
}

function liveGameDetail(overrides: Record<string, unknown> = {}) {
  return baseGameDetail({
    espn_event_id: "401857098",
    status: "live",
    status_label: "4:13 - 1st",
    away: {
      id: "129153",
      abbrev: "GS",
      name: "Golden State Valkyries",
      score: 10,
      color: "#553987",
      logo_url: null,
    },
    home: {
      id: "21",
      abbrev: "PHX",
      name: "Phoenix Mercury",
      score: 9,
      color: "#E56020",
      logo_url: null,
    },
    fg_made: 1,
    fg_attempted: 2,
    matchup_prediction: null,
    projected_starters: null,
    season_leaders: null,
    injuries: null,
    box_score: null,
    ...overrides,
  });
}

describe("GameDetailPage", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("routes scheduled games to WnbaPregameCenter with starters", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401857099",
            source_label: "Kalshi",
            kickoff: "2026-07-30T23:00Z",
            as_of: null,
            away_win_pct: null,
            home_win_pct: null,
            timeline: [],
            unavailable_reason: "no_market",
          }),
        };
      }
      return {
        ok: true,
        json: async () => baseGameDetail(),
      };
    });

    renderGameDetail("401857099");

    expect(await screen.findByTestId("wnba-pregame-center")).toBeInTheDocument();
    expect(screen.getByText(/Projected starters/i)).toBeInTheDocument();
    expect(screen.getByText("Natasha Howard")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back/i })).toHaveAttribute(
      "href",
      "/wnba/matchups",
    );
    const shell = screen.getByRole("link", { name: /back/i }).parentElement;
    expect(shell).toHaveClass("md:pr-0", "lg:pl-0");
    expect(shell).not.toHaveClass("md:pr-32");
    expect(document.querySelector("[data-right-column]")).toBeNull();
    expect(screen.queryByTestId("wnba-live-center")).not.toBeInTheDocument();
  });

  it("scheduled preview uses the NBA game wrap and Predictions board", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401857099",
            source_label: "Kalshi",
            kickoff: "2026-07-30T23:00Z",
            as_of: null,
            away_win_pct: null,
            home_win_pct: null,
            timeline: [],
            unavailable_reason: "no_market",
          }),
        };
      }
      return {
        ok: true,
        json: async () => baseGameDetail(),
      };
    });

    renderGameDetail("401857099");

    const wrap = await screen.findByTestId("wnba-pregame-center");
    expect(wrap).toHaveClass(
      "@container/game",
      "flex",
      "w-full",
      "flex-col",
      "gap-[13px]",
    );
    expect(await screen.findByRole("heading", { name: "Predictions" })).toBeInTheDocument();
    expect(screen.queryByText("Matchup prediction")).not.toBeInTheDocument();
    expect(document.querySelector(".bg-\\[\\#141414\\]")).toBeNull();
    expect(screen.getByRole("heading", { name: "Predictions" }).closest("section")).toHaveClass(
      "nba-board",
    );

    const meta = screen.getByTestId("wnba-game-header-meta");
    const banner = screen.getByTestId("wnba-game-header-banner");
    const tabs = screen.getByTestId("wnba-game-header-tabs");
    const boards = screen.getByTestId("wnba-game-boards");
    expect(meta.parentElement).toBe(wrap);
    expect(banner.parentElement).toBe(wrap);
    expect(tabs.parentElement).toBe(wrap);
    expect(boards.parentElement).toBe(wrap);
  });

  function mockWnbaLiveFetch(
    status: "live" | "halftime" | "final",
    espnEventId: string,
  ) {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: espnEventId,
            source_label: "Kalshi",
            kickoff: "2026-07-29T23:00:00Z",
            as_of: "2026-07-29T23:40:00Z",
            away_win_pct: 46,
            home_win_pct: 54,
            timeline: [
              { ts: 1753827600, away_win_pct: 48, home_win_pct: 52 },
              { ts: 1753829400, away_win_pct: 46, home_win_pct: 54 },
            ],
            period_markers: [{ label: "Q1", start_ts: 1753827600 }],
            unavailable_reason: null,
          }),
        };
      }
      return {
        ok: true,
        json: async () =>
          liveGameDetail({
            status,
            status_label:
              status === "final"
                ? "Final"
                : status === "halftime"
                  ? "Halftime"
                  : "4:13 - 1st",
            espn_event_id: espnEventId,
          }),
      };
    });
  }

  it("routes live games to WnbaLiveCenter", async () => {
    mockWnbaLiveFetch("live", "401857098");

    renderGameDetail("401857098");

    expect(await screen.findByTestId("wnba-live-center")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back/i })).toHaveAttribute(
      "href",
      "/wnba/matchups",
    );
    expect(screen.getByTestId("wnba-game-header-banner")).toBeInTheDocument();
    expect(screen.getByText(/Shot chart/i)).toBeInTheDocument();
    expect(screen.queryByText(/Matchup prediction/i)).not.toBeInTheDocument();
    expect(screen.queryByTestId("wnba-pregame-center")).not.toBeInTheDocument();
  });

  it("routes final games to WnbaFinalCenter", async () => {
    mockWnbaLiveFetch("final", "401857100");

    renderGameDetail("401857100");

    expect(await screen.findByTestId("wnba-final-center")).toBeInTheDocument();
    expect(screen.queryByTestId("wnba-live-center")).not.toBeInTheDocument();
    expect(screen.queryByTestId("wnba-pregame-center")).not.toBeInTheDocument();
  });

  it("routes halftime games to WnbaLiveCenter", async () => {
    mockWnbaLiveFetch("halftime", "401857101");

    renderGameDetail("401857101");

    expect(await screen.findByTestId("wnba-live-center")).toBeInTheDocument();
  });

  it("live detail page has no legacy #141414, amber, or violet chrome", async () => {
    mockWnbaLiveFetch("live", "401857098");

    renderGameDetail("401857098");

    expect(await screen.findByTestId("wnba-live-center")).toBeInTheDocument();
    expect(document.body.innerHTML).not.toMatch(/#141414/);
    expect(document.querySelector(".text-amber-300")).toBeNull();
    expect(document.querySelector(".bg-violet-500")).toBeNull();
  });
});
