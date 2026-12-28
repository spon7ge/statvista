import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflPregameCenter } from "./NflPregameCenter";

const fetchNflTeamPreview = vi.fn();
const fetchNflKalshiPrediction = vi.fn();

vi.mock("@/features/nfl/hooks/useNflOdds", () => ({
  useNflOdds: () => ({ data: null, isPending: false }),
}));

vi.mock("@/features/nfl/hooks/useNflGameLines", () => ({
  useNflGameLines: () => ({ data: null, isPending: false }),
}));

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNflTeamPreview: (...args: unknown[]) => fetchNflTeamPreview(...args),
    fetchNflKalshiPrediction: (...args: unknown[]) =>
      fetchNflKalshiPrediction(...args),
  };
});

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

function follows(earlier: HTMLElement, later: HTMLElement): boolean {
  return Boolean(
    earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

function scheduledDetail() {
  return buildNflGameDetailFixture({
    espnEventId: "401873140",
    status: "scheduled",
    statusLabel: "8:15 PM ET",
    broadcast: "Prime Video",
    gameDate: "2026-12-24",
    kickoff: "2026-12-25T01:15:00Z",
    away: {
      id: "34",
      abbrev: "HOU",
      name: "Houston Texans",
      score: null,
      color: "#021018",
      alternateColor: null,
      logoUrl: null,
      record: "5-9",
      last5: "2-3",
    },
    home: {
      id: "21",
      abbrev: "PHI",
      name: "Philadelphia Eagles",
      score: null,
      color: "#06424d",
      alternateColor: null,
      logoUrl: null,
      record: "4-10",
      last5: "2-3",
    },
    projectedStarters: {
      note: "from each team's depth chart",
      away: [{ jersey: "7", name: "C.J. Stroud", position: "QB", gtd: false }],
      home: [{ jersey: "2", name: "Joe Milton III", position: "QB", gtd: false }],
    },
    gameLeaders: {
      leaders: [
        {
          key: "pass_yds",
          label: "PASS",
          rank: 1,
          value: "3729",
          playerId: "4432577",
          name: "C.J. Stroud",
          lastName: "Stroud",
          teamAbbrev: "HOU",
          side: "away",
          headshotUrl: null,
        },
      ],
    },
    seasonTeamStats: {
      away: {
        pts: 23.1,
        ypg: 352.9,
        passYpg: 267.6,
        rushYpg: 85.3,
        ptsAllowed: 21.1,
        ypgAllowed: 341,
        passYpgAllowed: 229.1,
        rushYpgAllowed: 111.9,
        ptsRank: null,
        ypgRank: null,
        passYpgRank: null,
        rushYpgRank: null,
        ptsAllowedRank: null,
        ypgAllowedRank: null,
        passYpgAllowedRank: null,
        rushYpgAllowedRank: null,
      },
      home: {
        pts: 18.6,
        ypg: 287.7,
        passYpg: 195.5,
        rushYpg: 92.2,
        ptsAllowed: 26.1,
        ypgAllowed: 376.1,
        passYpgAllowed: 243.9,
        rushYpgAllowed: 132.2,
        ptsRank: null,
        ypgRank: null,
        passYpgRank: null,
        rushYpgRank: null,
        ptsAllowedRank: null,
        ypgAllowedRank: null,
        passYpgAllowedRank: null,
        rushYpgAllowedRank: null,
      },
    },
    matchupPrediction: {
      awayWinPct: 74,
      homeWinPct: 26,
      sourceLabel: "ESPN game projection",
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
  });
}

describe("NflPregameCenter", () => {
  beforeEach(() => {
    fetchNflTeamPreview.mockReset();
    fetchNflKalshiPrediction.mockReset();
    fetchNflKalshiPrediction.mockResolvedValue({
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
    });
    fetchNflTeamPreview.mockResolvedValue({
      side: "away",
      team: {
        id: "34",
        abbrev: "HOU",
        name: "Houston Texans",
        logo_url: null,
      },
      leaders: [],
      roster: [],
    });
  });

  it("shows Preview next to both team nicknames inside the header", () => {
    renderWithClient(<NflPregameCenter detail={scheduledDetail()} />);

    expect(screen.getByTestId("nfl-game-header-meta")).toHaveTextContent(
      "Prime Video",
    );
    expect(screen.getByRole("tab", { name: "Preview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(
      within(screen.getByTestId("nfl-game-header-tabs")).getByRole("tab", {
        name: "Texans",
      }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("nfl-game-header-tabs")).getByRole("tab", {
        name: "Eagles",
      }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("tablist")).toHaveLength(1);
  });

  it("places Predictions, Odds, Injury report, and Game Info in the right column", () => {
    renderWithClient(<NflPregameCenter detail={scheduledDetail()} />);

    const left = screen.getByTestId("nfl-preview-left-column");
    const right = screen.getByTestId("nfl-preview-right-column");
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
    expect(
      within(left).queryByRole("heading", { name: "Hot streaks" }),
    ).not.toBeInTheDocument();
    expect(follows(leaders, teamStats)).toBe(true);
    expect(follows(prediction, odds)).toBe(true);
    expect(follows(odds, injuries)).toBe(true);
    expect(follows(injuries, gameInfo)).toBe(true);
    expect(
      within(left).queryByRole("heading", { name: "Predictions" }),
    ).not.toBeInTheDocument();
    expect(
      within(right).queryByRole("heading", { name: "Team Stats" }),
    ).not.toBeInTheDocument();
  });

  it("places Hot streaks between Projected Starters and Game Leaders", () => {
    const detail = scheduledDetail();
    detail.hotStreaks = {
      players: [
        {
          stat: "rec_yds",
          label: "receiving yards",
          playerId: "1",
          playerKey: "nico collins",
          name: "Nico Collins",
          teamAbbrev: "HOU",
          side: "away",
          headshotUrl: null,
          last3Avg: "128.0",
          seasonAvg: "84.0",
          diff: "44.0",
          games: [120, 131, 133],
        },
      ],
    };
    renderWithClient(<NflPregameCenter detail={detail} />);

    const left = screen.getByTestId("nfl-preview-left-column");
    const starters = within(left).getByRole("heading", {
      name: "Projected Starters",
    });
    const streaks = within(left).getByRole("heading", { name: "Hot streaks" });
    const leaders = within(left).getByRole("heading", { name: "Game Leaders" });
    expect(follows(starters, streaks)).toBe(true);
    expect(follows(streaks, leaders)).toBe(true);
    expect(screen.getByText("Last 3 games vs season average")).toBeInTheDocument();
    expect(screen.getByText("season avg: 84.0")).toBeInTheDocument();
    expect(screen.queryByText(/above the usual/)).not.toBeInTheDocument();
  });

  it("loads the away team season averages from the team tab", async () => {
    const user = userEvent.setup();
    renderWithClient(<NflPregameCenter detail={scheduledDetail()} />);

    await user.click(screen.getByRole("tab", { name: "Texans" }));

    expect(await screen.findByTestId("nfl-team-preview")).toBeInTheDocument();
  });

  it("stacks team leaders above passing, rushing, receiving, and defense on the team tab", async () => {
    fetchNflTeamPreview.mockResolvedValue({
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
          rank: 8,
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
    });
    const user = userEvent.setup();
    renderWithClient(<NflPregameCenter detail={scheduledDetail()} />);

    await user.click(screen.getByRole("tab", { name: "Texans" }));

    const boards = await screen.findByTestId("nfl-game-boards");
    expect(boards).not.toHaveClass("@[648px]/game:columns-2");

    const leaders = await screen.findByRole("heading", { name: "Team Leaders" });
    const passing = screen.getByRole("heading", { name: "Passing" });
    const rushing = screen.getByRole("heading", { name: "Rushing" });
    const receiving = screen.getByRole("heading", { name: "Receiving" });
    const defense = screen.getByRole("heading", { name: "Defense" });
    expect(follows(leaders, passing)).toBe(true);
    expect(follows(passing, rushing)).toBe(true);
    expect(follows(rushing, receiving)).toBe(true);
    expect(follows(receiving, defense)).toBe(true);
    expect(screen.getByTestId("nfl-team-preview")).toHaveClass("flex-col");
  });
});
