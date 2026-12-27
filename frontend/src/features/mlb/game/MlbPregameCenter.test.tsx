import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MlbPregameCenter } from "./MlbPregameCenter";
import { mlbScheduledDetail } from "../lib/testFixtures";
import type {
  ApiMlbGamePropsResponse,
  ApiMlbLineupGame,
  ApiMlbLineupMatchupResponse,
  ApiMlbOddsResponse,
  ApiMlbTeamPreviewResponse,
} from "@/shared/lib/api";

const fetchMlbLineups = vi.fn();
const fetchMlbGameProps = vi.fn();
const fetchMlbTeamPreview = vi.fn();
const useMlbLineupMatchup = vi.fn(() => ({
  data: null as ApiMlbLineupMatchupResponse | null,
}));
const useMlbOdds = vi.fn(() => ({ data: null as ApiMlbOddsResponse | null }));

const fetchMlbKalshiPrediction = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchMlbLineups: (...args: unknown[]) => fetchMlbLineups(...args),
  fetchMlbGameProps: (...args: unknown[]) => fetchMlbGameProps(...args),
  fetchMlbTeamPreview: (...args: unknown[]) => fetchMlbTeamPreview(...args),
  fetchMlbKalshiPrediction: (...args: unknown[]) =>
    fetchMlbKalshiPrediction(...args),
}));

vi.mock("@/features/mlb/hooks/useMlbLineupMatchup", () => ({
  useMlbLineupMatchup: (...args: unknown[]) => useMlbLineupMatchup(...args),
}));

vi.mock("@/features/mlb/hooks/useMlbOdds", () => ({
  useMlbOdds: (...args: unknown[]) => useMlbOdds(...args),
}));

vi.mock("@/features/mlb/hooks/useMlbGameLines", () => ({
  useMlbGameLines: () => ({ data: null, isPending: false }),
}));

const emptyGameProps: ApiMlbGamePropsResponse = {
  as_of: null,
  app: "prizepicks",
  game_pk: mlbScheduledDetail.mlbGamePk,
  away_abbrev: null,
  home_abbrev: null,
  categories: [],
  error: null,
};

const emptyTeamPreview: ApiMlbTeamPreviewResponse = {
  side: "away",
  team: {
    id: "120",
    abbrev: "WSH",
    name: "Washington Nationals",
    logo_url: null,
  },
  batting_leaders: [],
  pitching_leaders: [],
  batting_roster: [],
  pitching_roster: [],
};

const judgeGameProps: ApiMlbGamePropsResponse = {
  ...emptyGameProps,
  categories: [
    {
      stat: "home_runs",
      label: "Home Runs",
      players: [
        {
          player_name: "A. Judge",
          team_abbrev: "NYY",
          headshot_url: null,
          line: 0.5,
          over: { american: 270, book: "fanduel" },
          under: null,
        },
      ],
    },
  ],
};

const completeLineupGame: ApiMlbLineupGame = {
  away_abbrev: "wsh",
  home_abbrev: "phi",
  status: null,
  away: {
    pitcher: { name: "MacKenzie Gore", hand: "L", era: "3.40", record: "8-6" },
    batters: Array.from({ length: 9 }, (_, i) => ({
      order: i + 1,
      name: `Away Batter ${i + 1}`,
      position: "OF",
      hand: "L",
    })),
  },
  home: {
    pitcher: { name: "Zack Wheeler", hand: "R", era: "2.80", record: "10-4" },
    batters: Array.from({ length: 9 }, (_, i) => ({
      order: i + 1,
      name: `Home Batter ${i + 1}`,
      position: "OF",
      hand: "R",
    })),
  },
};

function renderWithClient(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
  );
}

describe("MlbPregameCenter", () => {
  beforeEach(() => {
    fetchMlbLineups.mockReset();
    fetchMlbGameProps.mockReset();
    fetchMlbGameProps.mockResolvedValue(emptyGameProps);
    fetchMlbTeamPreview.mockReset();
    fetchMlbTeamPreview.mockResolvedValue(emptyTeamPreview);
    fetchMlbKalshiPrediction.mockReset();
    fetchMlbKalshiPrediction.mockResolvedValue({
      mlb_game_pk: mlbScheduledDetail.mlbGamePk,
      source_label: "Kalshi",
      kickoff: mlbScheduledDetail.startTime,
      as_of: null,
      away_win_pct: null,
      home_win_pct: null,
      timeline: [],
      period_markers: [],
      unavailable_reason: "no_market",
    });
    useMlbLineupMatchup.mockClear();
    useMlbLineupMatchup.mockReturnValue({ data: null });
    useMlbOdds.mockClear();
    useMlbOdds.mockReturnValue({ data: null });
  });
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("renders header and projected lineups panel by default", () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);
    expect(screen.getByTestId("mlb-pregame-center")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-header-banner")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-projected-lineups")).toBeInTheDocument();
    expect(useMlbOdds).toHaveBeenLastCalledWith({ enabled: true });
  });

  it("renders the matching odds board on Preview", () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    useMlbOdds.mockReturnValue({
      data: {
        as_of: "2026-08-04T17:00:00Z",
        error: null,
        sportsbook: "pinnacle",
        games: [
          {
            away_abbrev: "WSH",
            home_abbrev: "PHI",
            game_date: mlbScheduledDetail.gameDate,
            sportsbook: "pinnacle",
            total: null,
            spread_line: null,
            spread_team_abbrev: null,
            board: {
              away: {
                moneyline: 113,
                spread: { line: 1.5, price: -182 },
                total: { side: "over", line: 7.5, price: -113 },
              },
              home: {
                moneyline: -115,
                spread: { line: -1.5, price: 174 },
                total: { side: "under", line: 7.5, price: 108 },
              },
            },
          },
        ],
      },
      isPending: false,
    });

    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);

    expect(screen.getByTestId("mlb-game-odds-board")).toBeInTheDocument();
    expect(screen.getAllByText("Pinnacle").length).toBeGreaterThan(0);
    expect(screen.getAllByText("+1.5").length).toBeGreaterThan(0);
  });

  it("shows a loading line instead of unavailable while the fetch is pending", () => {
    fetchMlbLineups.mockImplementation(() => new Promise(() => {}));
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);
    expect(screen.getByText("Loading lineups…")).toBeInTheDocument();
    expect(screen.queryByText("Lineups unavailable")).not.toBeInTheDocument();
  });

  it("shows unavailable when no complete matching lineup exists for the game", async () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);
    expect(
      await screen.findByText("Lineups unavailable"),
    ).toBeInTheDocument();
  });

  it("shows projected lineups when a case-insensitive abbrev match with both complete sides exists", async () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [completeLineupGame],
    });
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);
    expect(await screen.findByText("MacKenzie Gore")).toBeInTheDocument();
    expect(screen.getByText("Away Batter 1")).toBeInTheDocument();
    expect(fetchMlbLineups).toHaveBeenCalledWith(mlbScheduledDetail.gameDate);
  });

  it("loads matchup enrichment for a complete Preview lineup", async () => {
    const matchup: ApiMlbLineupMatchupResponse = {
      date: mlbScheduledDetail.gameDate,
      away_abbrev: "WSH",
      home_abbrev: "PHI",
      status: "expected",
      source: "rotowire+statsapi",
      fetched_at: "2026-08-04T17:00:00Z",
      away: {
        pitcher: {
          name: "MacKenzie Gore",
          hand: "L",
          mlbam_id: 669022,
          wins: 8,
          losses: 6,
          era: "3.40",
          innings_pitched: "121.2",
          strikeouts: 142,
          whip: "1.21",
          k_per_9: "10.52",
          bb_per_9: "3.10",
          strikeout_walk_ratio: "3.39",
        },
        batters: [],
      },
      home: {
        pitcher: {
          name: "Zack Wheeler",
          hand: "R",
          mlbam_id: 554430,
          wins: 10,
          losses: 4,
          era: "2.80",
          innings_pitched: "132.0",
          strikeouts: 151,
          whip: "0.98",
          k_per_9: "10.30",
          bb_per_9: "2.05",
          strikeout_walk_ratio: "5.03",
        },
        batters: [],
      },
    };
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [completeLineupGame],
    });
    useMlbLineupMatchup.mockReturnValue({ data: matchup });

    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);

    expect(await screen.findByText("1.21")).toBeInTheDocument();
    expect(useMlbLineupMatchup).toHaveBeenLastCalledWith({
      dateEt: mlbScheduledDetail.gameDate,
      away: mlbScheduledDetail.away.abbrev,
      home: mlbScheduledDetail.home.abbrev,
      enabled: true,
    });
  });

  it("prefers a later complete match when an earlier same-abbrev entry is incomplete", async () => {
    const incompleteGame: ApiMlbLineupGame = {
      ...completeLineupGame,
      home: { ...completeLineupGame.home, batters: [] },
    };
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [incompleteGame, completeLineupGame],
    });
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);
    expect(await screen.findByText("MacKenzie Gore")).toBeInTheDocument();
    expect(screen.getByText("Away Batter 1")).toBeInTheDocument();
  });

  it("treats an incomplete lineup (missing batters) as unavailable", async () => {
    const incompleteGame: ApiMlbLineupGame = {
      ...completeLineupGame,
      home: { ...completeLineupGame.home, batters: [] },
    };
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [incompleteGame],
    });
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);
    expect(
      await screen.findByText("Lineups unavailable"),
    ).toBeInTheDocument();
  });

  it("does not fetch team preview on Preview tab", async () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);
    expect(screen.getByTestId("mlb-projected-lineups")).toBeInTheDocument();
    await waitFor(() => expect(fetchMlbTeamPreview).not.toHaveBeenCalled());
  });

  it("loads team preview on Away tab", async () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    fetchMlbTeamPreview.mockResolvedValue({
      ...emptyTeamPreview,
      side: "away",
      batting_leaders: [
        {
          key: "hr",
          label: "HR",
          rank: 12,
          value: "28",
          player_id: "1",
          last_name: "Smith",
          headshot_url: null,
        },
      ],
    });
    const user = userEvent.setup();
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);

    await user.click(
      screen.getByRole("tab", { name: /washington nationals/i }),
    );

    expect(await screen.findByTestId("mlb-team-preview")).toBeInTheDocument();
    expect(fetchMlbTeamPreview).toHaveBeenCalledWith({
      gamePk: mlbScheduledDetail.mlbGamePk,
      side: "away",
    });
    expect(useMlbOdds).toHaveBeenLastCalledWith({ enabled: false });
    expect(
      screen.queryByText(/preview coming soon/i),
    ).not.toBeInTheDocument();
  });

  it("loads team preview on Home tab", async () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    fetchMlbTeamPreview.mockResolvedValue({
      ...emptyTeamPreview,
      side: "home",
      team: {
        id: "143",
        abbrev: "PHI",
        name: "Philadelphia Phillies",
        logo_url: null,
      },
    });
    const user = userEvent.setup();
    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);

    await user.click(
      screen.getByRole("tab", { name: /philadelphia phillies/i }),
    );

    expect(await screen.findByTestId("mlb-team-preview")).toBeInTheDocument();
    expect(fetchMlbTeamPreview).toHaveBeenCalledWith({
      gamePk: mlbScheduledDetail.mlbGamePk,
      side: "home",
    });
    expect(useMlbOdds).toHaveBeenLastCalledWith({ enabled: false });
  });

  it("stacks lineups, leaders, and team stats beside predictions, odds, injuries, and game info", () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    renderWithClient(
      <MlbPregameCenter
        detail={{
          ...mlbScheduledDetail,
          gameLeaders: {
            leaders: [
              {
                key: "hr",
                label: "HR",
                rank: 1,
                value: "42",
                playerId: "p1",
                lastName: "Schwarber",
                teamAbbrev: "PHI",
                side: "home",
                headshotUrl: null,
              },
            ],
          },
          seasonTeamStats: {
            away: {
              hr: 1,
              r: 2,
              h: 3,
              avg: ".200",
              obp: ".300",
              slg: ".400",
              era: "4.00",
              so: 10,
              bb: 5,
              hrRank: null,
              rRank: null,
              hRank: null,
              avgRank: null,
              obpRank: null,
              slgRank: null,
              eraRank: null,
              soRank: null,
              bbRank: null,
            },
            home: {
              hr: 2,
              r: 3,
              h: 4,
              avg: ".250",
              obp: ".350",
              slg: ".450",
              era: "3.50",
              so: 12,
              bb: 4,
              hrRank: null,
              rRank: null,
              hRank: null,
              avgRank: null,
              obpRank: null,
              slgRank: null,
              eraRank: null,
              soRank: null,
              bbRank: null,
            },
          },
          injuries: { away: [], home: [] },
        }}
      />,
    );

    const left = screen.getByTestId("mlb-preview-left-column");
    const right = screen.getByTestId("mlb-preview-right-column");
    const lineups = screen.getByTestId("mlb-projected-lineups");
    const leaders = screen.getByRole("heading", { name: "Game Leaders" });
    const teamStats = screen.getByRole("heading", { name: "Team Stats" });
    const prediction = screen.getByRole("heading", { name: "Predictions" });
    const odds = screen.getByRole("heading", { name: "Odds" });
    const injuries = screen.getByRole("heading", { name: /Injur/i });
    const gameInfo = screen.getByRole("heading", { name: "Game Info" });

    expect(left).toContainElement(lineups);
    expect(left).toContainElement(leaders);
    expect(left).toContainElement(teamStats);
    expect(right).toContainElement(prediction);
    expect(right).toContainElement(odds);
    expect(right).toContainElement(injuries);
    expect(right).toContainElement(gameInfo);
    expect(
      lineups.compareDocumentPosition(leaders) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      leaders.compareDocumentPosition(teamStats) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      prediction.compareDocumentPosition(odds) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      odds.compareDocumentPosition(injuries) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      injuries.compareDocumentPosition(gameInfo) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(screen.queryByTestId("mlb-matchup-prediction")).not.toBeInTheDocument();
  });

  it("does not offer a Props tab or fetch game props", async () => {
    fetchMlbLineups.mockResolvedValue({
      date: mlbScheduledDetail.gameDate,
      fetched_at: "2026-08-04T10:00:00-04:00",
      source: "rotowire",
      games: [],
    });
    fetchMlbGameProps.mockResolvedValue(judgeGameProps);

    renderWithClient(<MlbPregameCenter detail={mlbScheduledDetail} />);

    expect(screen.getByTestId("mlb-projected-lineups")).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Props" })).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-game-props-grid")).not.toBeInTheDocument();
    await waitFor(() => expect(fetchMlbGameProps).not.toHaveBeenCalled());
  });
});
