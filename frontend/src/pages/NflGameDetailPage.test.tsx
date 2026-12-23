import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { NflGameDetailPage } from "./NflGameDetailPage";

function apiPayload() {
  return {
    espn_event_id: "401873139",
    league: "nfl",
    status: "live",
    status_label: "Q3 7:40",
    game_date: "2026-12-22",
    kickoff: "2026-12-22T18:00:00Z",
    venue: "Arrowhead Stadium",
    venue_city: "Kansas City",
    venue_state: "MO",
    broadcast: "ESPN / ABC",
    officials: [{ name: "Shawn Smith", order: 5, position: "Referee" }],
    away: {
      id: "17",
      abbrev: "NE",
      name: "New England Patriots",
      score: 13,
      color: "#002a5c",
      alternate_color: null,
      logo_url: null,
      record: "7-6",
    },
    home: {
      id: "12",
      abbrev: "KC",
      name: "Kansas City Chiefs",
      score: 14,
      color: "#e31837",
      alternate_color: null,
      logo_url: null,
      record: "9-4",
    },
    line_score: { periods: ["1", "2", "3"], away: [7, 6, 0], home: [7, 7, 0] },
    situation: {
      possession_team_id: "12",
      down: 2,
      distance: 7,
      yard_line: 87,
      yards_to_endzone: 13,
      down_distance_text: "2nd & 7 at NE 13",
      possession_text: "NE 13",
      last_play_text: "K.Walker up the middle to NE 13 for 3 yards (G.Jacas).",
    },
    last_play_text: "K.Walker up the middle to NE 13 for 3 yards (G.Jacas).",
    scoring_plays: [],
    drives: [],
    win_probability: null,
    box_score: null,
    team_stats: [],
    matchup_prediction: null,
    projected_starters: null,
    season_team_stats: null,
    game_leaders: null,
    injuries: null,
    fetched_at: "",
  };
}

function renderGameDetail(espnEventId: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/nfl/games/${espnEventId}`]}>
        <Routes>
          <Route path="/nfl/games/:espnEventId" element={<NflGameDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("NflGameDetailPage", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the NFL live header and Summary/Boxscore tabs", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => apiPayload(),
    });

    renderGameDetail("401873139");

    expect(await screen.findByTestId("nfl-live-center")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-broadcast-header")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Boxscore" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "← Back" })).toHaveAttribute(
      "href",
      "/nfl/matchups",
    );
  });

  it("routes scheduled NFL games to NflPregameCenter", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/odds/today")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "",
            sportsbook: "",
            games: [],
            book_boards: [],
            error: null,
          }),
        };
      }
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401873140",
            source_label: "Kalshi",
            kickoff: "2026-12-25T01:15:00Z",
            as_of: "2026-12-22T21:21:00Z",
            away_win_pct: 74,
            home_win_pct: 26,
            timeline: [
              { ts: 1766000000, away_win_pct: 70, home_win_pct: 30 },
              { ts: 1766003600, away_win_pct: 74, home_win_pct: 26 },
            ],
            unavailable_reason: null,
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          ...apiPayload(),
          espn_event_id: "401873140",
          status: "scheduled",
          status_label: "8:15 PM ET",
          kickoff: "2026-12-25T01:15:00Z",
          away: {
            ...apiPayload().away,
            abbrev: "HOU",
            name: "Houston Texans",
            score: null,
            record: "5-9",
            last_5: "2-3",
          },
          home: {
            ...apiPayload().home,
            abbrev: "PHI",
            name: "Philadelphia Eagles",
            score: null,
            record: "4-10",
            last_5: "2-3",
          },
        }),
      };
    });

    renderGameDetail("401873140");

    expect(await screen.findByTestId("nfl-pregame-center")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Preview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Texans" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Eagles" })).toBeInTheDocument();
  });

  it("routes final NFL games to NflFinalCenter", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({
        ...apiPayload(),
        status: "final",
        status_label: "Final",
        away: { ...apiPayload().away, score: 23 },
        home: { ...apiPayload().home, score: 20 },
      }),
    });

    renderGameDetail("401873139");

    expect(await screen.findByTestId("nfl-final-center")).toBeInTheDocument();
    expect(screen.queryByTestId("nfl-live-center")).not.toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Boxscore" })).toBeInTheDocument();
    expect(screen.getByText("Final")).toBeInTheDocument();
    expect(screen.queryByTestId("nfl-field")).not.toBeInTheDocument();
    expect(screen.getByTestId("nfl-play-feed")).toBeInTheDocument();
  });

  it("shows unable to load when the game request fails", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 502 });

    renderGameDetail("401873139");

    expect(await screen.findByText("Unable to load game")).toBeInTheDocument();
  });
});
