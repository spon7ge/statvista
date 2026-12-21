import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type {
  ApiWnbaGamePropsResponse,
  ApiWnbaOddsResponse,
  ApiWnbaTeamPreviewResponse,
} from "@/shared/lib/api";
import { buildScheduledDetail } from "../lib/testFixtures";
import type { GameDetailGameLeaders, GameDetailSeasonTeamStatLine } from "../lib/types";
import { WnbaPregameCenter } from "./WnbaPregameCenter";

const useWnbaOdds = vi.fn(() => ({
  data: null as ApiWnbaOddsResponse | null,
  isPending: false,
}));

const fetchWnbaGameProps = vi.fn();
const fetchWnbaTeamPreview = vi.fn();

vi.mock("@/features/basketball/hooks/useWnbaOdds", () => ({
  useWnbaOdds: (...args: unknown[]) => useWnbaOdds(...args),
}));

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchWnbaGameProps: (...args: unknown[]) => fetchWnbaGameProps(...args),
    fetchWnbaTeamPreview: (...args: unknown[]) => fetchWnbaTeamPreview(...args),
  };
});

const emptyGameProps: ApiWnbaGamePropsResponse = {
  as_of: "2026-08-10T00:00:00Z",
  app: "prizepicks",
  espn_event_id: "401749001",
  away_abbrev: "MIN",
  home_abbrev: "TOR",
  categories: [],
  error: null,
};

const collierGameProps: ApiWnbaGamePropsResponse = {
  ...emptyGameProps,
  categories: [
    {
      stat: "points",
      label: "Points",
      players: [
        {
          player_name: "N. Collier",
          team_abbrev: "MIN",
          headshot_url: null,
          line: 22.5,
          over: { american: -110, book: "fanduel" },
          under: null,
        },
      ],
    },
  ],
};

const emptyTeamPreview: ApiWnbaTeamPreviewResponse = {
  side: "away",
  team: {
    id: "16",
    abbrev: "MIN",
    name: "Minnesota Lynx",
    logo_url: null,
  },
  leaders: [],
  roster: [],
};

const nullRanks = {
  ptsRank: null,
  fgPctRank: null,
  fg3PctRank: null,
  ftPctRank: null,
  rebRank: null,
  astRank: null,
  stlRank: null,
  blkRank: null,
  toRank: null,
} as const;

const awayLine: GameDetailSeasonTeamStatLine = {
  pts: 92,
  fgPct: ".460",
  fg3Pct: ".350",
  ftPct: ".820",
  reb: 34,
  ast: 22,
  stl: 8,
  blk: 4,
  to: 13,
  ...nullRanks,
};

const homeLine: GameDetailSeasonTeamStatLine = {
  pts: 88,
  fgPct: ".440",
  fg3Pct: ".330",
  ftPct: ".790",
  reb: 36,
  ast: 20,
  stl: 7,
  blk: 5,
  to: 14,
  ...nullRanks,
};

const gameLeaders: GameDetailGameLeaders = {
  leaders: [
    {
      key: "ppg",
      label: "PPG",
      rank: 1,
      value: "26.6",
      playerId: "p1",
      lastName: "Collier",
      teamAbbrev: "MIN",
      side: "away",
      headshotUrl: null,
    },
    {
      key: "rpg",
      label: "RPG",
      rank: 2,
      value: "9.1",
      playerId: "p2",
      lastName: "Nurse",
      teamAbbrev: "TOR",
      side: "home",
      headshotUrl: null,
    },
    {
      key: "apg",
      label: "APG",
      rank: 3,
      value: "6.2",
      playerId: "p3",
      lastName: "Williams",
      teamAbbrev: "MIN",
      side: "away",
      headshotUrl: null,
    },
  ],
};

const scheduledWithPreview = buildScheduledDetail({
  matchupPrediction: {
    awayWinPct: 67,
    homeWinPct: 33,
    sourceLabel: "ESPN game projection",
  },
  projectedStarters: {
    note: "from each team's last game",
    away: [
      { jersey: "1", name: "Natasha Howard", position: "F", gtd: false },
    ],
    home: [
      { jersey: "10", name: "Maria Conde", position: "F", gtd: false },
    ],
  },
  seasonLeaders: {
    away: [
      { stat: "points", label: "Points", name: "Player A", value: "20.1" },
    ],
    home: [
      { stat: "points", label: "Points", name: "Player B", value: "18.5" },
    ],
  },
  injuries: {
    away: [],
    home: [],
  },
  seasonTeamStats: { away: awayLine, home: homeLine },
  gameLeaders,
});

function renderWithClient(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
  );
}

function follows(earlier: HTMLElement, later: HTMLElement): boolean {
  return Boolean(
    earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

describe("WnbaPregameCenter", () => {
  beforeEach(() => {
    useWnbaOdds.mockReset();
    useWnbaOdds.mockReturnValue({ data: null, isPending: false });
    fetchWnbaGameProps.mockReset();
    fetchWnbaGameProps.mockResolvedValue(emptyGameProps);
    fetchWnbaTeamPreview.mockReset();
    fetchWnbaTeamPreview.mockResolvedValue(emptyTeamPreview);
  });
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("uses pregame broadcast header with Preview tab selected by default", () => {
    renderWithClient(<WnbaPregameCenter detail={scheduledWithPreview} />);

    expect(screen.getByTestId("wnba-pregame-center")).toBeInTheDocument();
    expect(
      screen.getByTestId("wnba-pregame-broadcast-header"),
    ).toBeInTheDocument();
    expect(screen.getByText("Jul 30 7:00 PM")).toBeInTheDocument();
    expect(
      screen.getByRole("tab", { name: "Preview" }),
    ).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByRole("tab", { name: /summary/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: /^box$/i })).not.toBeInTheDocument();
  });

  it("renders two-column preview with approved section order", () => {
    renderWithClient(<WnbaPregameCenter detail={scheduledWithPreview} />);

    const grid = screen.getByTestId("wnba-preview-lineups-odds-grid");
    expect(grid).toHaveClass("lg:grid-cols-2");

    const left = screen.getByTestId("wnba-preview-left-column");
    const right = screen.getByTestId("wnba-preview-right-column");
    expect(grid).toContainElement(left);
    expect(grid).toContainElement(right);

    const starters = within(left).getByRole("heading", {
      name: /Projected starters/i,
    });
    const leaders = within(left).getByRole("heading", { name: "Game Leaders" });
    const teamStats = within(left).getByRole("heading", { name: "Team Stats" });
    const gameInfo = within(left).getByRole("heading", { name: "Game Info" });

    expect(follows(starters, leaders)).toBe(true);
    expect(follows(leaders, teamStats)).toBe(true);
    expect(follows(teamStats, gameInfo)).toBe(true);

    const odds = within(right).getByRole("heading", { name: "Odds" });
    const prediction = within(right).getByRole("heading", {
      name: /Matchup prediction/i,
    });
    const injuries = within(right).getByRole("heading", {
      name: /Injury report/i,
    });

    expect(follows(odds, prediction)).toBe(true);
    expect(follows(prediction, injuries)).toBe(true);
    expect(
      within(left).queryByRole("heading", { name: /Matchup prediction/i }),
    ).not.toBeInTheDocument();
    expect(
      within(right).queryByRole("heading", { name: "Team Stats" }),
    ).not.toBeInTheDocument();

    expect(screen.queryByText(/Season leaders/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Shot chart/i)).not.toBeInTheDocument();
  });

  it("does not fetch team preview on Preview tab", async () => {
    renderWithClient(<WnbaPregameCenter detail={scheduledWithPreview} />);
    expect(screen.getByTestId("wnba-preview-left-column")).toBeInTheDocument();
    await waitFor(() => expect(fetchWnbaTeamPreview).not.toHaveBeenCalled());
  });

  it("loads team preview on Away tab", async () => {
    fetchWnbaTeamPreview.mockResolvedValue({
      ...emptyTeamPreview,
      side: "away",
      leaders: [
        {
          key: "ppg",
          label: "PPG",
          rank: 1,
          value: "26.6",
          player_id: "1",
          last_name: "Collier",
          headshot_url: null,
        },
      ],
    });
    const user = userEvent.setup();
    renderWithClient(<WnbaPregameCenter detail={scheduledWithPreview} />);

    await user.click(
      screen.getByRole("tab", { name: scheduledWithPreview.away.name }),
    );

    expect(await screen.findByTestId("wnba-team-preview")).toBeInTheDocument();
    expect(fetchWnbaTeamPreview).toHaveBeenCalledWith({
      espnEventId: scheduledWithPreview.espnEventId,
      side: "away",
    });
    expect(
      screen.queryByTestId("wnba-pregame-away-placeholder"),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("wnba-preview-left-column"),
    ).not.toBeInTheDocument();
  });

  it("loads team preview on Home tab", async () => {
    fetchWnbaTeamPreview.mockResolvedValue({
      ...emptyTeamPreview,
      side: "home",
      team: {
        id: "5",
        abbrev: "NYL",
        name: "New York Liberty",
        logo_url: null,
      },
    });
    const user = userEvent.setup();
    renderWithClient(<WnbaPregameCenter detail={scheduledWithPreview} />);

    await user.click(
      screen.getByRole("tab", { name: scheduledWithPreview.home.name }),
    );

    expect(await screen.findByTestId("wnba-team-preview")).toBeInTheDocument();
    expect(fetchWnbaTeamPreview).toHaveBeenCalledWith({
      espnEventId: scheduledWithPreview.espnEventId,
      side: "home",
    });
    expect(
      screen.queryByTestId("wnba-pregame-home-placeholder"),
    ).not.toBeInTheDocument();
  });

  it("does not offer a Props tab or fetch game props", async () => {
    fetchWnbaGameProps.mockResolvedValue(collierGameProps);

    renderWithClient(<WnbaPregameCenter detail={scheduledWithPreview} />);

    expect(screen.getByTestId("wnba-preview-left-column")).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Props" })).not.toBeInTheDocument();
    expect(screen.queryByTestId("wnba-game-props-grid")).not.toBeInTheDocument();
    await waitFor(() => expect(fetchWnbaGameProps).not.toHaveBeenCalled());
  });
});
