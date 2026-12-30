import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppRouter } from "@/app/AppRouter";

function renderWithProviders(initialEntries: string[]) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={initialEntries}>
        <AppRouter />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("AppRouter", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
    });
    vi.stubGlobal("fetch", fetchMock);
    window.matchMedia = vi.fn().mockImplementation(() => ({
      matches: false,
      media: "",
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("redirects / to MLB matchups", async () => {
    renderWithProviders(["/"]);
    expect(
      await screen.findByRole("heading", { name: /^games$/i }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "MLB",
      }),
    ).toHaveAttribute("aria-current", "page");
  });

  it("renders About at /about", () => {
    renderWithProviders(["/about"]);
    expect(
      screen.getByRole("heading", { name: /^stats on\.$/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/sports research platform/i),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Alex Gonzalez/)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /tech stack/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /page not found/i }),
    ).not.toBeInTheDocument();
  });

  it("renders Contact at /contact with heading Contact and Send disabled", () => {
    renderWithProviders(["/contact"]);
    expect(
      screen.getByRole("heading", { name: /^contact$/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^send$/i })).toBeDisabled();
    expect(
      screen.queryByRole("heading", { name: /page not found/i }),
    ).not.toBeInTheDocument();
  });

  it("renders Simulations at /simulations with heading Simulations", () => {
    renderWithProviders(["/simulations"]);
    expect(
      screen.getByRole("heading", { name: /^simulations$/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /page not found/i }),
    ).not.toBeInTheDocument();
  });

  it("renders Blog at /blog with heading Blog and the listed post", () => {
    renderWithProviders(["/blog"]);
    expect(
      screen.getByRole("heading", { name: /^blog$/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /hot last five/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /page not found/i }),
    ).not.toBeInTheDocument();
  });

  it("renders FAQ at /faq with heading FAQ", () => {
    renderWithProviders(["/faq"]);
    expect(
      screen.getByRole("heading", { name: /^faq$/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /what is statvista/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "FAQ" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(
      screen.queryByRole("heading", { name: /page not found/i }),
    ).not.toBeInTheDocument();
  });

  it("renders a blog post at /blog/:slug", () => {
    renderWithProviders(["/blog/how-much-is-a-hot-last-five-worth"]);
    expect(
      screen.getByRole("heading", {
        name: /how much is a hot last five worth/i,
      }),
    ).toBeInTheDocument();
  });

  it("renders not found for unknown blog slug", () => {
    renderWithProviders(["/blog/does-not-exist"]);
    expect(
      screen.getByRole("heading", { name: /page not found/i }),
    ).toBeInTheDocument();
  });

  it("renders not found for unknown paths", () => {
    const { container } = renderWithProviders(["/slate"]);
    expect(
      screen.getByRole("heading", { name: /page not found/i }),
    ).toBeInTheDocument();
    expect(container.querySelectorAll("[data-right-column]")).toHaveLength(1);
    expect(
      screen.getByRole("navigation", { name: "Primary" }),
    ).toBeInTheDocument();
  });

  it("renders WNBA matchups hub at /wnba/matchups", async () => {
    renderWithProviders(["/wnba/matchups"]);
    expect(
      await screen.findByRole("heading", { name: "Games" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("matchups-header")).toBeInTheDocument();
    const header = screen.getByTestId("matchups-header");
    expect(within(header).getByRole("link", { name: "WNBA" })).toHaveAttribute(
      "href",
      "/wnba/matchups",
    );
    expect(
      screen.queryByRole("heading", { name: /women.?s basketball/i }),
    ).not.toBeInTheDocument();
  });

  it("renders WNBA prop picks at /wnba/prop_picks", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/wnba/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [
              {
                player_name: "Rhyne Howard",
                headshot_url: null,
                team_abbrev: "ATL",
                opponent_abbrev: "IND",
                home_away: "away",
                stat: "assists",
                market_label: "Over 3.5 Assists",
                side: "over",
                line: 3.5,
                game_id: "401810001",
                game_start_at: "2099-07-31T23:30:00Z",
                anchor: {
                  book: "prizepicks",
                  american: -137,
                  url: null,
                  line: 3.5,
                  devig_pct: null,
                  over_american: -137,
                  under_american: -137,
                },
                books: [
                  { book: "prophetx", american: -115, url: null },
                  { book: "draftkings", american: -110, url: null },
                  { book: "fanduel", american: -108, url: null },
                  { book: "pinnacle", american: -105, url: null },
                  { book: "kalshi", american: -102, url: null },
                  { book: "polymarket", american: -101, url: null },
                  { book: "bovada", american: -104, url: null },
                  { book: "hardrock", american: -106, url: null },
                  { book: "fanatics", american: -107, url: null },
                ],
                fair_pct: null,
                ip_pct: 53,
                opp_def_rank: null,
                opp_def_label: null,
                opp_pace_rank: null,
                opp_pace_label: null,
                hit_l5: null,
                hit_l10: null,
                hit_l15: null,
                hit_h2h: null,
              },
            ],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });
    renderWithProviders(["/wnba/prop_picks"]);
    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Rhyne Howard")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Props" })[0]).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/wnba/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("redirects /wnba/prop_picks/player/:playerSlug to the research board", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/wnba/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/wnba/prop_picks/player/caitlin-clark?app=prizepicks"]);
    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("No board yet")).toBeInTheDocument();
    expect(screen.queryByTestId("wnba-player-props-odds-grid")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/wnba/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("renders NBA matchups slate at /nba/matchups", async () => {
    renderWithProviders(["/nba/matchups"]);
    expect(
      await screen.findByRole("heading", { name: "Games" }),
    ).toBeInTheDocument();
    expect(screen.queryByText(/coming soon/i)).not.toBeInTheDocument();
    expect(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "NBA",
      }),
    ).toHaveAttribute("href", "/nba/matchups");
    expect(
      screen.queryByRole("heading", { name: /men.?s basketball/i }),
    ).not.toBeInTheDocument();
  });

  it("renders NBA prop picks at /nba/prop_picks", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/nba/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-10-16", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/nba/prop_picks"]);

    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("No board yet")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/nba/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("renders NFL game detail at /nfl/games/:espnEventId", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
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
          }),
        };
      }
      if (String(url).includes("/api/nfl/games/")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401873139",
            league: "nfl",
            status: "live",
            status_label: "Q3 7:40",
            game_date: "2026-12-22",
            venue: "Arrowhead Stadium",
            venue_city: "Kansas City",
            venue_state: "MO",
            broadcast: "ESPN / ABC",
            officials: [],
            away: {
              id: "17",
              abbrev: "NE",
              name: "New England Patriots",
              score: 13,
              color: "#002a5c",
              logo_url: null,
              record: "7-6",
            },
            home: {
              id: "12",
              abbrev: "KC",
              name: "Kansas City Chiefs",
              score: 14,
              color: "#e31837",
              logo_url: null,
              record: "9-4",
            },
            line_score: null,
            situation: null,
            last_play_text: null,
            scoring_plays: [],
            drives: [],
            win_probability: null,
            box_score: null,
            team_stats: [],
            fetched_at: "",
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/nfl/games/401873139"]);
    expect(await screen.findByTestId("nfl-live-center")).toBeInTheDocument();
  });

  it("renders NFL matchups slate at /nfl/matchups", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/nfl/scoreboard/dates")) {
        return {
          ok: true,
          json: async () => ({
            dates: ["2026-12-20"],
            fetched_at: "",
          }),
        };
      }
      if (String(url).includes("/api/nfl/scoreboard")) {
        return {
          ok: true,
          json: async () => ({ date: "2026-12-20", fetched_at: "", games: [] }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });
    renderWithProviders(["/nfl/matchups"]);
    expect(
      await screen.findByRole("heading", { name: "Games" }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "NFL",
      }),
    ).toHaveAttribute("href", "/nfl/matchups");
  });

  it("renders NFL prop picks at /nfl/prop_picks", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/nfl/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-10-16", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/nfl/prop_picks"]);

    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("No board yet")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "NFL" }),
    ).toHaveAttribute("aria-current", "page");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/nfl/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("renders not found for retired tennis prop routes", () => {
    renderWithProviders(["/tennis/prop_picks"]);
    expect(
      screen.getByRole("heading", { name: /page not found/i }),
    ).toBeInTheDocument();
  });

  it("renders not found for retired tennis player prop URLs", () => {
    renderWithProviders(["/tennis/prop_picks/player/iga-swiatek"]);
    expect(
      screen.getByRole("heading", { name: /page not found/i }),
    ).toBeInTheDocument();
  });

  it("redirects NFL player prop URLs to the research board", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/nfl/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-10-16", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/nfl/prop_picks/player/patrick-mahomes?book=draftkings"]);

    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/nfl/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("redirects NBA player prop URLs to the research board", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/nba/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-10-16", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/nba/prop_picks/player/jayson-tatum?book=draftkings"]);

    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("No board yet")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/nba/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("renders NBA game detail at /nba/games/:espnEventId", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/nba/games/")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401810001",
            league: "nba",
            status: "scheduled",
            status_label: "7:00 PM ET",
            venue: "Crypto.com Arena",
            away: {
              id: "13",
              abbrev: "LAL",
              name: "Los Angeles Lakers",
              score: null,
              color: "#552583",
              logo_url: null,
            },
            home: {
              id: "9",
              abbrev: "GSW",
              name: "Golden State Warriors",
              score: null,
              color: "#1D428A",
              logo_url: null,
            },
            fg_made: 0,
            fg_attempted: 0,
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
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/nba/games/401810001"]);

    expect(await screen.findByTestId("nba-pregame-center")).toBeInTheDocument();
  });

  it("renders MLB matchups hub at /mlb/matchups", async () => {
    renderWithProviders(["/mlb/matchups"]);
    expect(
      await screen.findByRole("heading", { name: /^games$/i }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "MLB",
      }),
    ).toHaveAttribute("href", "/mlb/matchups");
    expect(
      screen.queryByText(/MLB matchups coming soon/i),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /major league baseball/i }),
    ).not.toBeInTheDocument();
  });

  it("renders MLB prop picks at /mlb/prop_picks", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/mlb/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/mlb/prop_picks"]);

    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("No board yet")).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "PrizePicks" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Props" })[0]).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/mlb/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("redirects /mlb/prop_picks/player/:playerSlug to the research board", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/mlb/props/board")) {
        return {
          ok: true,
          json: async () => ({
            as_of: "now",
            warnings: [],
            rows: [],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/mlb/prop_picks/player/aaron-judge?app=prizepicks"]);
    expect(
      await screen.findByRole("heading", { name: "Props" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("No board yet")).toBeInTheDocument();
    expect(screen.queryByTestId("mlb-player-props-odds-grid")).not.toBeInTheDocument();
    expect(screen.queryByText(/DraftKings/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Strikeouts/i)).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/mlb/props/board?book=prizepicks",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("renders MLB player profile shell at /mlb/players/:playerSlug", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/mlb/players/aaron-judge/profile")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            name: "Aaron Judge",
            slug: "aaron-judge",
            role: "hitting",
            team_abbrev: "NYY",
            team_name: "Yankees",
            team_color: "#0C2340",
            team_alternate_color: null,
            headshot_url: null,
            bio: null,
            season: null,
            career: null,
            l10: null,
            seasons: [],
            splits: [],
            games: [],
            hitting: null,
            pitching: null,
          }),
        };
      }
      if (url.includes("/props/board")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ as_of: "now", warnings: [], rows: [] }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });
    renderWithProviders(["/mlb/players/aaron-judge"]);
    expect(
      await screen.findByRole("heading", { name: "Aaron Judge" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Overview" })).toBeInTheDocument();
  });

  it("renders MLB game detail shell at /mlb/games/:gamePk", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/api/mlb/games/824971")) {
        return {
          ok: true,
          json: async () => ({
            mlb_game_pk: "824971",
            league: "mlb",
            status: "scheduled",
            status_label: "7:10 PM ET",
            venue: "Fenway Park",
            start_time: "2026-08-02T23:10:00Z",
            game_number: 1,
            away: {
              id: "111",
              abbrev: "BOS",
              name: "Boston Red Sox",
              score: null,
              color: "#BD3039",
              logo_url: null,
            },
            home: {
              id: "119",
              abbrev: "LAD",
              name: "Los Angeles Dodgers",
              score: null,
              color: "#005A9C",
              logo_url: null,
            },
            linescore: null,
            situation: null,
            plays: [],
            scoring_plays: [],
            box_score: null,
            win_probability: null,
            hit_chart: [],
            sources: ["statsapi"],
            fetched_at: "",
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });
    renderWithProviders(["/mlb/games/824971"]);
    expect(
      await screen.findByTestId("mlb-pregame-center"),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/MLB game detail coming soon/i),
    ).not.toBeInTheDocument();
  });

  it("renders game detail at /games/:espnEventId", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401857098",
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
      if (String(url).includes("/api/wnba/games/")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401857098",
            league: "wnba",
            status: "live",
            status_label: "4:13 - 1st",
            venue: "Mortgage Matchup Center",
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
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });
    renderWithProviders(["/games/401857098"]);
    expect(await screen.findByTestId("wnba-live-center")).toBeInTheDocument();
    expect(screen.queryByText("No live games")).not.toBeInTheDocument();
  });

  it("renders not found for retired WNBA hub routes", () => {
    renderWithProviders(["/wnba/leaders"]);
    expect(
      screen.getByRole("heading", { name: /page not found/i }),
    ).toBeInTheDocument();
  });

  it("renders win probability beneath shot chart and play-by-play", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/kalshi-prediction")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401857098",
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
      if (String(url).includes("/api/wnba/games/")) {
        return {
          ok: true,
          json: async () => ({
            espn_event_id: "401857098",
            league: "wnba",
            status: "live",
            status_label: "4:13 - 1st",
            venue: "Mortgage Matchup Center",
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
            latest_play: null,
            shots: [],
            plays: [],
            win_probability: {
              summary: "Above the midline favors PHX",
              timeline: [
                {
                  id: "wp-1",
                  period: 1,
                  clock: "4:29",
                  away_score: 10,
                  home_score: 8,
                  away_win_pct: 46,
                  home_win_pct: 54,
                  team_id: "21",
                },
              ],
              team_stats: [
                {
                  key: "field_goal_pct",
                  label: "FG%",
                  away_value: 41,
                  home_value: 49,
                  away_display: "14-34(41%)",
                  home_display: "18-37(49%)",
                },
              ],
            },
            matchup_prediction: null,
            projected_starters: null,
            season_leaders: null,
            injuries: null,
            box_score: null,
            fetched_at: "",
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });

    renderWithProviders(["/games/401857098"]);

    expect(await screen.findByText("Shot chart")).toBeInTheDocument();
    expect(await screen.findByText("Scoring Plays")).toBeInTheDocument();
    expect(await screen.findByText("Predictions")).toBeInTheDocument();
  });
});
