import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { NbaFinalCenter } from "./NbaFinalCenter";
import { NbaLiveCenter } from "./NbaLiveCenter";

const fetchNbaKalshiPrediction = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNbaKalshiPrediction: (...args: unknown[]) =>
      fetchNbaKalshiPrediction(...args),
  };
});

describe("NbaLiveCenter", () => {
  beforeEach(() => {
    fetchNbaKalshiPrediction.mockReset();
    fetchNbaKalshiPrediction.mockResolvedValue({
      espn_event_id: "401749001",
      source_label: "Kalshi",
      kickoff: "2026-12-24T00:30:00Z",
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
        { label: "Q3", start_ts: 1766536200 },
      ],
    });
  });

  it("renders the NBA in-game shell and broadcast header", () => {
    const detail = buildGameDetailFixture({ league: "nba", status: "live" });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <NbaLiveCenter detail={detail} />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByTestId("nba-game-header-banner")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByTestId("wnba-live-center")).not.toBeInTheDocument();
  });

  it("shows this game's PTS, REB, and AST leaders on the summary", async () => {
    const user = userEvent.setup();
    const detail = buildGameDetailFixture({
      league: "nba",
      status: "live",
      boxScore: {
        columns: ["MIN", "PTS", "REB", "AST"],
        away: [
          {
            name: "Stephen Curry",
            didNotPlay: false,
            values: ["32", "18", "4", "11"],
            espnAthleteId: "3975",
          },
        ],
        home: [
          {
            name: "Kevin Durant",
            didNotPlay: false,
            values: ["36", "31", "7", "4"],
            espnAthleteId: "3202",
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <NbaLiveCenter detail={detail} />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const summary = screen.getByRole("tabpanel", { name: "Summary" });
    expect(summary).toContainElement(screen.getByRole("heading", { name: "Top Performers" }));
    expect(screen.getByTestId("nba-top-performer-card-pts")).toHaveTextContent("Durant");
    expect(screen.getByTestId("nba-top-performer-card-pts")).toHaveTextContent("31");
    expect(screen.getByTestId("nba-top-performer-card-ast")).toHaveTextContent("Curry");
    expect(screen.getByTestId("nba-top-performer-card-ast")).toHaveTextContent("11");
    expect(screen.getByTestId("nba-top-performer-card-reb")).toHaveTextContent("Durant");
    expect(screen.getByTestId("nba-top-performer-card-reb")).toHaveTextContent("7");

    await user.click(screen.getByRole("tab", { name: "Boxscore" }));
    expect(screen.queryByRole("heading", { name: "Top Performers" })).not.toBeInTheDocument();
  });

  it.each(["live", "final"] as const)(
    "puts the chart and play-by-play on the left and the game rail on the right when %s",
    (status) => {
      const detail = buildGameDetailFixture({
        league: "nba",
        status,
        statusLabel: status === "final" ? "Final" : "Q3 5:12",
        boxScore: {
          columns: ["PTS", "AST", "REB"],
          away: [
            {
              name: "Stephen Curry",
              didNotPlay: false,
              values: ["30", "8", "5"],
            },
          ],
          home: [],
        },
      });
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      const Center = status === "final" ? NbaFinalCenter : NbaLiveCenter;
      render(
        <QueryClientProvider client={client}>
          <MemoryRouter initialEntries={["/?tab=summary"]}>
            <Center detail={detail} />
          </MemoryRouter>
        </QueryClientProvider>,
      );

      const boards = screen.getByTestId("nba-game-boards");
      expect(boards).toHaveAttribute("role", "tabpanel");
      const main = within(boards).getByTestId("nba-summary-main");
      const side = within(boards).getByTestId("nba-summary-side");
      expect(main.parentElement).toHaveClass("@[648px]/game:grid-cols-2");
      expect(
        main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      const shotChart = within(main).getByTestId("wnba-shot-chart");
      const playFeed = within(main).getByTestId("nba-play-feed");
      const quarter = within(side).getByTestId("nba-quarter-score-card");
      const winProb = within(side).getByTestId("nba-kalshi-prediction");
      const tracker = within(side).getByTestId("nba-line-tracker");
      const performers = within(side).getByRole("heading", {
        name: "Top Performers",
      });
      const teamStats = within(side).getByTestId("nba-team-stats-card");
      const gameInfo = within(side).getByTestId("nba-game-info");
      expect(within(side).queryByTestId("wnba-game-flow")).not.toBeInTheDocument();
      expect(within(side).getByRole("heading", { name: "Predictions" })).toBeInTheDocument();
      expect(side.firstElementChild).toBe(quarter);
      expect(within(boards).getByTestId("nba-top-performer-card-pts")).toHaveTextContent(
        "Curry",
      );
      expect(within(boards).getByTestId("nba-top-performer-card-pts")).toHaveTextContent(
        "30",
      );
      expect(shotChart).toHaveClass("nba-board");
      expect(quarter).toHaveClass("!p-0");
      expect(teamStats).toHaveClass("!p-0");
      for (const [earlier, later] of [
        [shotChart, playFeed],
        [quarter, winProb],
        [winProb, tracker],
        [tracker, performers],
        [performers, teamStats],
        [teamStats, gameInfo],
      ] as const) {
        expect(
          earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING,
        ).toBeTruthy();
      }
    },
  );
});
