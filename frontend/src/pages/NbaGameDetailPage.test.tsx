import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { NbaGameDetailPage } from "./NbaGameDetailPage";

function renderGameDetail(espnEventId: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/nba/games/${espnEventId}`]}>
        <Routes>
          <Route
            path="/nba/games/:espnEventId"
            element={<NbaGameDetailPage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function nbaGameDetail(status: "scheduled" | "live" | "halftime" | "final") {
  return {
    espn_event_id: "401810001",
    league: "nba",
    status,
    status_label:
      status === "scheduled"
        ? "7:00 PM ET"
        : status === "final"
          ? "Final"
          : "4:13 - 1st",
    venue: "Crypto.com Arena",
    away: {
      id: "13",
      abbrev: "LAL",
      name: "Los Angeles Lakers",
      score: status === "scheduled" ? null : 10,
      color: "#552583",
      logo_url: null,
    },
    home: {
      id: "9",
      abbrev: "GSW",
      name: "Golden State Warriors",
      score: status === "scheduled" ? null : 9,
      color: "#1D428A",
      logo_url: null,
    },
    fg_made: 1,
    fg_attempted: 2,
    latest_play: null,
    shots: [],
    plays: [],
    win_probability: null,
    matchup_prediction: null,
    projected_starters: null,
    season_leaders: null,
    injuries: null,
    box_score: null,
    fetched_at: "",
    kickoff: "2026-12-24T00:30Z",
  };
}

describe("NbaGameDetailPage", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("routes scheduled NBA games to NbaPregameCenter", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401810001",
            source_label: "Kalshi",
            kickoff: "2026-12-24T00:30Z",
            as_of: "2026-12-22T21:21:00Z",
            away_win_pct: 54,
            home_win_pct: 47,
            timeline: [
              { ts: 1766000000, away_win_pct: 52, home_win_pct: 49 },
              { ts: 1766003600, away_win_pct: 54, home_win_pct: 47 },
            ],
            unavailable_reason: null,
          }),
        };
      }
      return {
        ok: true,
        json: async () => nbaGameDetail("scheduled"),
      };
    });

    renderGameDetail("401810001");

    expect(await screen.findByTestId("nba-pregame-center")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back/i })).toHaveAttribute(
      "href",
      "/nba/matchups",
    );
  });

  function mockNbaGameFetch(status: "live" | "halftime" | "final") {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401810001",
            source_label: "Kalshi",
            kickoff: "2026-12-24T00:30Z",
            as_of: "2026-12-24T01:12:00Z",
            away_win_pct: 61,
            home_win_pct: 39,
            timeline: [
              { ts: 1766534400, away_win_pct: 55, home_win_pct: 45 },
              { ts: 1766536200, away_win_pct: 61, home_win_pct: 39 },
            ],
            unavailable_reason: null,
            period_markers: [
              { label: "Q1", start_ts: 1766534400 },
              { label: "Q2", start_ts: 1766535300 },
            ],
          }),
        };
      }
      return {
        ok: true,
        json: async () => nbaGameDetail(status),
      };
    });
  }

  it("routes live NBA games to NbaLiveCenter", async () => {
    mockNbaGameFetch("live");

    renderGameDetail("401810001");

    expect(await screen.findByTestId("nba-live-center")).toBeInTheDocument();
  });

  it("routes halftime NBA games to NbaLiveCenter", async () => {
    mockNbaGameFetch("halftime");

    renderGameDetail("401810001");

    expect(await screen.findByTestId("nba-live-center")).toBeInTheDocument();
  });

  it("routes final NBA games to NbaFinalCenter", async () => {
    mockNbaGameFetch("final");

    renderGameDetail("401810001");

    expect(await screen.findByTestId("nba-final-center")).toBeInTheDocument();
    const shell = screen.getByTestId("nba-final-center").parentElement;
    expect(shell).toHaveClass("md:pr-0");
    expect(shell).not.toHaveClass("md:pr-32");
    expect(document.querySelector("[data-right-column]")).toBeNull();
  });

  it("keeps the three header rows as direct children of the game wrap", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401810001",
            source_label: "Kalshi",
            kickoff: "2026-12-24T00:30Z",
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
        json: async () => nbaGameDetail("scheduled"),
      };
    });

    renderGameDetail("401810001");

    const wrap = await screen.findByTestId("nba-pregame-center");
    expect(wrap).toHaveClass(
      "@container/game",
      "flex",
      "w-full",
      "flex-col",
      "gap-[13px]",
    );

    const meta = screen.getByTestId("nba-game-header-meta");
    const banner = screen.getByTestId("nba-game-header-banner");
    const tabs = screen.getByTestId("nba-game-header-tabs");
    const boards = screen.getByTestId("nba-game-boards");

    expect(meta.parentElement).toBe(wrap);
    expect(banner.parentElement).toBe(wrap);
    expect(tabs.parentElement).toBe(wrap);
    expect(boards.parentElement).toBe(wrap);
    expect(meta).toHaveClass("h-[45px]", "rounded-t-[16px]", "border-t");
    expect(banner).toHaveClass("sticky", "h-[90px]", "-mt-[13px]");
    expect(tabs).toHaveClass("rounded-b-[16px]", "border-b", "-mt-[13px]");
    expect(screen.getByTestId("nba-preview-right-column")).toBeInTheDocument();
  });
});
