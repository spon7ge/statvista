import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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

function kalshiPredictionPayload() {
  return {
    espn_event_id: "401873139",
    source_label: "Kalshi",
    kickoff: "2026-12-22T18:00:00Z",
    as_of: "2026-12-22T20:12:00Z",
    away_win_pct: 61,
    home_win_pct: 39,
    timeline: [
      { ts: 1766426400, away_win_pct: 55, home_win_pct: 45 },
      { ts: 1766428200, away_win_pct: 61, home_win_pct: 39 },
    ],
    unavailable_reason: null,
    period_markers: [
      { label: "Q1", start_ts: 1766426400 },
      { label: "Q2", start_ts: 1766427300 },
    ],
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
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => kalshiPredictionPayload(),
        };
      }
      return {
        ok: true,
        json: async () => apiPayload(),
      };
    });

    renderGameDetail("401873139");

    expect(await screen.findByTestId("nfl-live-center")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-live-center")).toHaveClass(
      "@container/game",
      "flex",
      "w-full",
      "flex-col",
      "gap-[13px]",
    );
    expect(screen.getByTestId("nfl-game-header-meta")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-game-header-banner")).toBeInTheDocument();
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
            period_markers: [],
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
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => kalshiPredictionPayload(),
        };
      }
      return {
        ok: true,
        json: async () => ({
          ...apiPayload(),
          status: "final",
          status_label: "Final",
          away: { ...apiPayload().away, score: 23 },
          home: { ...apiPayload().home, score: 20 },
        }),
      };
    });

    renderGameDetail("401873139");

    expect(await screen.findByTestId("nfl-final-center")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-final-center")).toHaveClass("@container/game");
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

  it("links live box-score and top-performer names to the NFL profile", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => kalshiPredictionPayload(),
        };
      }
      return {
        ok: true,
        json: async () => ({
          ...apiPayload(),
          box_score: {
            away: [
              {
                name: "passing",
                columns: ["C/ATT", "YDS"],
                athletes: [
                  {
                    name: "Tommy DeVito",
                    espn_athlete_id: "1",
                    headshot_url: null,
                    stats: ["11/17", "130"],
                  },
                ],
              },
            ],
            home: [],
          },
        }),
      };
    });

    renderGameDetail("401873139");

    expect(await screen.findByRole("link", { name: "DeVito" })).toHaveAttribute(
      "href",
      "/nfl/players/tommy-devito",
    );

    await user.click(screen.getByRole("tab", { name: "Boxscore" }));
    expect(screen.getByRole("link", { name: "Tommy DeVito" })).toHaveAttribute(
      "href",
      "/nfl/players/tommy-devito",
    );
  });

  it("links pregame leaders, starters, injuries, and team preview names", async () => {
    const user = userEvent.setup();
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
            timeline: [],
            unavailable_reason: null,
            period_markers: [],
          }),
        };
      }
      if (String(url).includes("/team-preview")) {
        return {
          ok: true,
          json: async () => ({
            side: "away",
            team: {
              id: "34",
              abbrev: "HOU",
              name: "Houston Texans",
              logo_url: null,
            },
            leaders: [
              {
                key: "pass_yds",
                label: "PASS",
                rank: 1,
                value: "3729",
                player_id: "4432577",
                name: "C.J. Stroud",
                last_name: "Stroud",
                headshot_url: null,
              },
            ],
            roster: [
              {
                player_id: "4432577",
                name: "C.J. Stroud",
                jersey: "7",
                position: "QB",
                gp: 14,
                pass_cmp: "300",
                pass_att: "470",
                pass_pct: "63.8",
                pass_att_g: "33.6",
                pass_yds: "3729",
                pass_avg: "7.9",
                pass_yds_g: "266.4",
                pass_td: "27",
                ints: "8",
                pass_rtg: "99.1",
                pass_td_pct: "5.7",
                pass_int_pct: "1.7",
                pass_lng: "54",
                pass_sck: "30",
                pass_sck_yds: "180",
                rush_att: "40",
                rush_att_g: "2.9",
                rush_yds: "232",
                rush_ypc: "5.8",
                rush_yds_g: "16.6",
                rush_td: "1",
                rush_lng: "22",
                rec: "0",
                rec_tgt: "0",
                rec_g: "0.0",
                rec_yds: "0",
                rec_avg: null,
                rec_yds_g: "0.0",
                rec_td: "0",
                rec_lng: null,
                scrim_plays: "40",
                scrim_yds: "232",
                tackles: "0",
                sacks: "0",
                def_tkl: "0",
                def_ast: "0",
                def_comb: "0",
                def_tfl: "0",
                def_pdef: "0",
                def_int: "0",
                def_int_yds: "0",
                def_int_avg: null,
                def_td: "0",
                def_int_lng: null,
                headshot_url: null,
              },
            ],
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
          projected_starters: {
            note: "from each team's depth chart",
            away: [
              { jersey: "7", name: "C.J. Stroud", position: "QB", gtd: false },
            ],
            home: [
              { jersey: "1", name: "Jalen Hurts", position: "QB", gtd: false },
            ],
          },
          game_leaders: {
            leaders: [
              {
                key: "pass_yds",
                label: "PASS",
                rank: 1,
                value: "3729",
                player_id: "4432577",
                name: "C.J. Stroud",
                last_name: "Stroud",
                team_abbrev: "HOU",
                side: "away",
                headshot_url: null,
              },
            ],
          },
          injuries: {
            away: [
              {
                name: "Dylan Horton",
                position: "DE",
                status: "Injured Reserve",
                detail: "Achilles",
              },
            ],
            home: [],
          },
        }),
      };
    });

    renderGameDetail("401873140");

    expect(await screen.findByRole("link", { name: "C.J. Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
    expect(screen.getByRole("link", { name: "Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
    expect(screen.getByRole("link", { name: "Dylan Horton" })).toHaveAttribute(
      "href",
      "/nfl/players/dylan-horton",
    );

    await user.click(screen.getByRole("tab", { name: "Texans" }));
    expect(await screen.findByRole("link", { name: "Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
    for (const link of screen.getAllByRole("link", { name: "C.J. Stroud" })) {
      expect(link).toHaveAttribute("href", "/nfl/players/cj-stroud");
    }
  });
});
