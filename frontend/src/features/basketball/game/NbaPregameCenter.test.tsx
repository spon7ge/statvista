import { describe, expect, it, vi } from "vitest";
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

vi.mock("@/features/basketball/hooks/useNbaOdds", () => ({
  useNbaOdds: () => ({ data: null, isPending: false }),
}));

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
  it("shows Preview and Players tabs", () => {
    const detail = buildScheduledDetail({ league: "nba" });

    renderWithClient(<NbaPregameCenter detail={detail} />);

    expect(screen.getByTestId("nba-pregame-center")).toBeInTheDocument();
    expect(
      screen.getByTestId("nba-pregame-broadcast-header"),
    ).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Preview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Players" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Props" })).toBeInTheDocument();
    expect(
      screen.queryByRole("tab", { name: detail.away.name }),
    ).not.toBeInTheDocument();
  });

  it("places Game Leaders above Team Stats and the prediction above Game Info", () => {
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
      name: /Projected starters/i,
    });
    const leaders = within(left).getByRole("heading", { name: "Game Leaders" });
    const teamStats = within(left).getByRole("heading", { name: "Team Stats" });
    const prediction = within(left).getByRole("heading", {
      name: /Matchup prediction/i,
    });
    const gameInfo = within(left).getByRole("heading", { name: "Game Info" });

    expect(follows(starters, leaders)).toBe(true);
    expect(follows(leaders, teamStats)).toBe(true);
    expect(follows(teamStats, prediction)).toBe(true);
    expect(follows(prediction, gameInfo)).toBe(true);
    expect(
      within(right).queryByRole("heading", { name: "Team Stats" }),
    ).not.toBeInTheDocument();
    expect(
      within(right).queryByRole("heading", { name: "Game Leaders" }),
    ).not.toBeInTheDocument();
    expect(within(right).getByRole("heading", { name: "Odds" })).toBeInTheDocument();
    expect(
      within(right).getByRole("heading", { name: /Injury report/i }),
    ).toBeInTheDocument();
  });

  it("opens the players table from the Players tab", async () => {
    const detail = buildScheduledDetail({ league: "nba" });
    const user = userEvent.setup();
    renderWithClient(<NbaPregameCenter detail={detail} />);

    await user.click(screen.getByRole("tab", { name: "Players" }));

    expect(await screen.findByTestId("nba-players-tab")).toBeInTheDocument();
    expect(screen.getByText("Luka Doncic")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "LAL" }));
    expect(screen.queryByText("Luka Doncic")).not.toBeInTheDocument();
  });
});
