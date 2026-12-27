import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { NbaFinalCenter } from "./NbaFinalCenter";
import { NbaLiveCenter } from "./NbaLiveCenter";

describe("NbaLiveCenter", () => {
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
      const winProb = within(side).getByTestId("wnba-game-flow");
      const tracker = within(side).getByTestId("nba-line-tracker");
      const performers = within(side).getByRole("heading", {
        name: "Top Performers",
      });
      const teamStats = within(side).getByTestId("nba-team-stats-card");
      const gameInfo = within(side).getByTestId("nba-game-info");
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
