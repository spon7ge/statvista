import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { buildScheduledDetail } from "../lib/testFixtures";
import type {
  GameDetailGameLeaders,
  GameDetailSeasonTeamStatLine,
} from "../lib/types";
import { NbaPregameCenter } from "./NbaPregameCenter";

const fetchNbaTeamPreview = vi.fn();
const fetchNbaKalshiPrediction = vi.fn();

vi.mock("@/features/basketball/hooks/useNbaOdds", () => ({
  useNbaOdds: () => ({ data: null, isPending: false }),
}));

vi.mock("@/features/basketball/hooks/useNbaGameLines", () => ({
  useNbaGameLines: () => ({ data: null, isPending: false }),
}));

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNbaTeamPreview: (...args: unknown[]) => fetchNbaTeamPreview(...args),
    fetchNbaKalshiPrediction: (...args: unknown[]) =>
      fetchNbaKalshiPrediction(...args),
  };
});

vi.mock("@/features/basketball/hooks/useGamePlayers", () => ({
  useGamePlayers: () => ({
    isPending: false,
    isError: false,
    data: {
      espn_event_id: "1",
      as_of_date: "2026-12-17",
      stats_as_of: {
        fetched_at: "2026-12-17T00:00:00Z",
        through_date: "2026-12-16",
        age_hours: 2,
        stale: false,
      },
      warnings: [],
      away: {
        side: "away",
        team: {
          abbrev: "DAL",
          name: "Dallas Mavericks",
          form: { record: "10-5", last_10: "7-3", home: "6-2", away: "4-3" },
          allowed: { pts: 110.2, pts_rank: 8 },
        },
        leaders: [],
        players: [
          {
            player_key: "luka doncic",
            espn_athlete_id: "1",
            name: "Luka Doncic",
            jersey: "77",
            position: "G",
            headshot_url: null,
            injury_status: null,
            season: {
              gp: 10,
              min: 36,
              pts: 32.5,
              reb: 8,
              ast: 9,
              stl: 1,
              blk: 0,
              tov: 3,
              fg_pct: 50,
              fg3m: null,
              fg3_pct: 38,
              ft_pct: 80,
              pra: null,
            },
            l5: null,
            l10: {
              gp: 5,
              min: 36,
              pts: 36,
              reb: 8,
              ast: 9,
              stl: 1,
              blk: 0,
              tov: 3,
              fg_pct: 50,
              fg3m: 4,
              fg3_pct: 40,
              ft_pct: 80,
              pra: 53,
            },
            advanced: { usg_pct: "35.0" },
            last_game: null,
          },
        ],
      },
      home: {
        side: "home",
        team: {
          abbrev: "LAL",
          name: "Los Angeles Lakers",
          form: { record: null, last_10: null, home: null, away: null },
          allowed: { pts: null, pts_rank: null },
        },
        leaders: [],
        players: [],
      },
    },
  }),
}));

function renderWithClient(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

const seasonLine: GameDetailSeasonTeamStatLine = {
  pts: 110,
  fgPct: ".470",
  fg3Pct: ".360",
  ftPct: ".800",
  reb: 44,
  ast: 26,
  stl: 8,
  blk: 5,
  to: 13,
  ptsRank: null,
  fgPctRank: null,
  fg3PctRank: null,
  ftPctRank: null,
  rebRank: null,
  astRank: null,
  stlRank: null,
  blkRank: null,
  toRank: null,
};

function follows(earlier: HTMLElement, later: HTMLElement): boolean {
  return Boolean(
    earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

describe("NbaPregameCenter", () => {
  beforeEach(() => {
    fetchNbaTeamPreview.mockReset();
    fetchNbaKalshiPrediction.mockReset();
    fetchNbaKalshiPrediction.mockResolvedValue({
      espn_event_id: "401749001",
      source_label: "Kalshi",
      kickoff: "2026-12-24T00:30:00Z",
      as_of: "2026-12-22T21:21:00Z",
      away_win_pct: 62,
      home_win_pct: 38,
      timeline: [
        { ts: 1766000000, away_win_pct: 60, home_win_pct: 40 },
        { ts: 1766003600, away_win_pct: 62, home_win_pct: 38 },
      ],
      unavailable_reason: null,
    });
    fetchNbaTeamPreview.mockResolvedValue({
      side: "away",
      team: {
        id: "away1",
        abbrev: "MIN",
        name: "Minnesota Lynx",
        logo_url: null,
      },
      leaders: [],
      roster: [],
    });
  });

  it("shows Preview next to both team nicknames inside the header", () => {
    const detail = buildScheduledDetail({
      league: "nba",
      broadcast: "NBC/Peacock",
      away: {
        id: "dal",
        abbrev: "DAL",
        name: "Dallas Mavericks",
        score: null,
        record: "16-11",
        last10: "6-4",
        color: "#00538C",
        logoUrl: null,
      },
      home: {
        id: "gsw",
        abbrev: "GSW",
        name: "Golden State Warriors",
        score: null,
        record: "15-13",
        last10: "5-5",
        color: "#1D428A",
        logoUrl: null,
      },
    });

    renderWithClient(<NbaPregameCenter detail={detail} />);

    expect(screen.getByTestId("nba-game-header-meta")).toHaveTextContent(
      "NBC/Peacock",
    );
    expect(screen.getByRole("tab", { name: "Preview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByRole("tab", { name: "Players" })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Props" })).not.toBeInTheDocument();
    expect(
      within(screen.getByTestId("nba-game-header-tabs")).getByRole("tab", {
        name: "Mavericks",
      }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("nba-game-header-tabs")).getByRole("tab", {
        name: "Warriors",
      }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("tablist")).toHaveLength(1);
  });

  it("places Predictions, Odds, Injury report, and Game Info in the right column", () => {
    const gameLeaders: GameDetailGameLeaders = {
      leaders: [
        {
          key: "ppg",
          label: "PPG",
          rank: 1,
          value: "28.4",
          playerId: "p1",
          lastName: "Durant",
          teamAbbrev: "HOU",
          side: "away",
          headshotUrl: null,
        },
      ],
    };
    const detail = buildScheduledDetail({
      league: "nba",
      projectedStarters: {
        note: "from each team's last game",
        away: [
          { jersey: "7", name: "Kevin Durant", position: "SF", gtd: false },
        ],
        home: [
          { jersey: "14", name: "Zach Edey", position: "C", gtd: false },
        ],
      },
      seasonTeamStats: { away: seasonLine, home: seasonLine },
      matchupPrediction: {
        awayWinPct: 62,
        homeWinPct: 38,
        sourceLabel: "ESPN game projection",
      },
      gameLeaders,
      injuries: { away: [], home: [] },
    });

    renderWithClient(<NbaPregameCenter detail={detail} />);

    const left = screen.getByTestId("nba-preview-left-column");
    const right = screen.getByTestId("nba-preview-right-column");
    const starters = within(left).getByRole("heading", {
      name: "Projected Starters",
    });
    const leaders = within(left).getByRole("heading", { name: "Game Leaders" });
    const teamStats = within(left).getByRole("heading", { name: "Team Stats" });
    const prediction = within(right).getByRole("heading", {
      name: "Predictions",
    });
    const odds = within(right).getByRole("heading", { name: "Odds" });
    const injuries = within(right).getByRole("heading", {
      name: /Injury report/i,
    });
    const gameInfo = within(right).getByRole("heading", { name: "Game Info" });

    expect(follows(starters, leaders)).toBe(true);
    expect(follows(leaders, teamStats)).toBe(true);
    expect(
      within(left).queryByRole("heading", { name: "Hot streaks" }),
    ).not.toBeInTheDocument();
    expect(follows(prediction, odds)).toBe(true);
    expect(follows(odds, injuries)).toBe(true);
    expect(follows(injuries, gameInfo)).toBe(true);
    expect(
      within(left).queryByRole("heading", { name: "Predictions" }),
    ).not.toBeInTheDocument();
    expect(
      within(right).queryByRole("heading", { name: "Team Stats" }),
    ).not.toBeInTheDocument();
    expect(screen.getByTestId("nba-game-info")).toHaveClass(
      "nba-board",
      "break-inside-avoid-column",
    );
    expect(screen.getByTestId("nba-season-team-stats")).toHaveClass("!p-0");
  });

  it("places Hot streaks after Projected Starters and before Game Leaders", () => {
    const detail = buildScheduledDetail({
      league: "nba",
      projectedStarters: {
        note: "from each team's last game",
        away: [
          { jersey: "7", name: "Kevin Durant", position: "SF", gtd: false },
        ],
        home: [
          { jersey: "14", name: "Zach Edey", position: "C", gtd: false },
        ],
      },
      gameLeaders: {
        leaders: [
          {
            key: "ppg",
            label: "PPG",
            rank: 1,
            value: "28.4",
            playerId: "p1",
            lastName: "Durant",
            teamAbbrev: "HOU",
            side: "away",
            headshotUrl: null,
          },
        ],
      },
      hotStreaks: {
        players: [
          {
            stat: "pts",
            label: "points",
            playerId: "1",
            playerKey: "devin booker",
            name: "Devin Booker",
            teamAbbrev: "PHX",
            side: "home",
            headshotUrl: null,
            last5Avg: "36.4",
            seasonAvg: "26.5",
            diff: "9.9",
            games: [30, 34, 38, 40, 40],
          },
        ],
      },
    });

    renderWithClient(<NbaPregameCenter detail={detail} />);

    const left = screen.getByTestId("nba-preview-left-column");
    const starters = within(left).getByRole("heading", {
      name: "Projected Starters",
    });
    const streaks = within(left).getByRole("heading", { name: "Hot streaks" });
    const leaders = within(left).getByRole("heading", { name: "Game Leaders" });
    expect(follows(starters, streaks)).toBe(true);
    expect(follows(streaks, leaders)).toBe(true);
  });

  it("loads the away team season averages from the team tab", async () => {
    const user = userEvent.setup();
    const detail = buildScheduledDetail({
      league: "nba",
      away: {
        id: "dal",
        abbrev: "DAL",
        name: "Dallas Mavericks",
        score: null,
        record: "16-11",
        last10: "6-4",
        color: "#00538C",
        logoUrl: null,
      },
      home: {
        id: "gsw",
        abbrev: "GSW",
        name: "Golden State Warriors",
        score: null,
        record: "15-13",
        last10: "5-5",
        color: "#1D428A",
        logoUrl: null,
      },
    });
    renderWithClient(<NbaPregameCenter detail={detail} />);

    await user.click(screen.getByRole("tab", { name: "Mavericks" }));

    expect(await screen.findByTestId("nba-team-preview")).toBeInTheDocument();
    expect(
      screen.queryByTestId("nba-preview-left-column"),
    ).not.toBeInTheDocument();
  });

  it("stacks team leaders above season averages on the team tab", async () => {
    fetchNbaTeamPreview.mockResolvedValue({
      side: "away",
      team: {
        id: "dal",
        abbrev: "DAL",
        name: "Dallas Mavericks",
        logo_url: null,
      },
      leaders: [
        {
          key: "ppg",
          label: "PPG",
          rank: 1,
          value: "32.5",
          player_id: "1",
          last_name: "Doncic",
          name: "Luka Doncic",
          headshot_url: null,
        },
      ],
      roster: [
        {
          player_id: "1",
          name: "L. Doncic",
          jersey: "77",
          position: "G",
          gp: 10,
          gs: 10,
          min: "36.0",
          pts: "32.5",
          reb: "8.0",
          ast: "9.0",
          stl: "1.0",
          blk: "0.4",
          to: "3.0",
          fgm: "11.0",
          fga: "22.0",
          fg_pct: ".500",
          fg3m: "4.0",
          fg3a: "10.0",
          fg3_pct: ".400",
          ftm: "6.5",
          fta: "8.0",
          ft_pct: ".810",
          oreb: "0.8",
          dreb: "7.2",
          pf: "2.1",
          usg_pct: "35.0",
          efg_pct: "55.0",
          ts_pct: "60.0",
          ast_pct: "40.0",
          ast_to: "3.0",
          oreb_pct: "2.0",
          dreb_pct: "18.0",
          reb_pct: "10.0",
          tov_pct: "12.0",
          off_rtg: "118.0",
          def_rtg: "110.0",
          net_rtg: "8.0",
          pie: "18.0",
          plus_minus: null,
          headshot_url: null,
        },
      ],
    });
    const user = userEvent.setup();
    const detail = buildScheduledDetail({
      league: "nba",
      away: {
        id: "dal",
        abbrev: "DAL",
        name: "Dallas Mavericks",
        score: null,
        record: "16-11",
        last10: "6-4",
        color: "#00538C",
        logoUrl: null,
      },
      home: {
        id: "gsw",
        abbrev: "GSW",
        name: "Golden State Warriors",
        score: null,
        record: "15-13",
        last10: "5-5",
        color: "#1D428A",
        logoUrl: null,
      },
    });
    renderWithClient(<NbaPregameCenter detail={detail} />);

    await user.click(screen.getByRole("tab", { name: "Mavericks" }));

    const boards = await screen.findByTestId("nba-game-boards");
    expect(boards).not.toHaveClass("@[648px]/game:columns-2");

    const leaders = await screen.findByRole("heading", { name: "Team Leaders" });
    const season = screen.getByRole("heading", { name: "Season averages" });
    expect(follows(leaders, season)).toBe(true);
    expect(screen.getByTestId("nba-team-preview")).toHaveClass("flex-col");
  });
});
