import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { WnbaFinalCenter } from "./WnbaFinalCenter";
import { WnbaLiveCenter } from "./WnbaLiveCenter";

function renderCenter(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/?tab=summary"]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("WnbaLiveCenter", () => {
  it("renders the WNBA in-game shell and broadcast header", () => {
    renderCenter(
      <WnbaLiveCenter detail={buildGameDetailFixture({ status: "live" })} />,
    );

    expect(screen.getByTestId("wnba-game-header-banner")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByTestId("nba-live-center")).not.toBeInTheDocument();
  });

  it("shows this game's PTS, REB, and AST leaders on the summary", async () => {
    const user = userEvent.setup();
    renderCenter(
      <WnbaLiveCenter
        detail={buildGameDetailFixture({
          status: "live",
          boxScore: {
            columns: ["MIN", "PTS", "REB", "AST"],
            away: [
              {
                name: "Kayla Thornton",
                didNotPlay: false,
                values: ["25", "18", "4", "11"],
              },
            ],
            home: [
              {
                name: "Alyssa Thomas",
                didNotPlay: false,
                values: ["30", "31", "7", "4"],
              },
            ],
          },
        })}
      />,
    );

    const summary = screen.getByRole("tabpanel", { name: "Summary" });
    expect(summary).toContainElement(
      screen.getByRole("heading", { name: "Top Performers" }),
    );
    expect(screen.getByTestId("wnba-top-performer-card-pts")).toHaveTextContent(
      "Thomas",
    );
    expect(screen.getByTestId("wnba-top-performer-card-pts")).toHaveTextContent(
      "31",
    );
    expect(screen.getByTestId("wnba-top-performer-card-ast")).toHaveTextContent(
      "Thornton",
    );
    expect(screen.getByTestId("wnba-top-performer-card-ast")).toHaveTextContent(
      "11",
    );
    expect(screen.getByTestId("wnba-top-performer-card-reb")).toHaveTextContent(
      "Thomas",
    );
    expect(screen.getByTestId("wnba-top-performer-card-reb")).toHaveTextContent(
      "7",
    );

    await user.click(screen.getByRole("tab", { name: "Boxscore" }));
    expect(
      screen.queryByRole("heading", { name: "Top Performers" }),
    ).not.toBeInTheDocument();
  });

  it.each(["live", "final"] as const)(
    "puts the chart and play-by-play on the left and the game rail on the right when %s",
    (status) => {
      const Center = status === "final" ? WnbaFinalCenter : WnbaLiveCenter;
      renderCenter(
        <Center
          detail={buildGameDetailFixture({
            status,
            statusLabel: status === "final" ? "Final" : "Q3 5:12",
            boxScore: {
              columns: ["PTS", "AST", "REB"],
              away: [
                {
                  name: "Kayla Thornton",
                  didNotPlay: false,
                  values: ["30", "8", "5"],
                },
              ],
              home: [],
            },
          })}
        />,
      );

      const boards = screen.getByTestId("wnba-game-boards");
      expect(boards).toHaveAttribute("role", "tabpanel");
      const main = within(boards).getByTestId("wnba-summary-main");
      const side = within(boards).getByTestId("wnba-summary-side");
      expect(main.parentElement).toHaveClass("@[648px]/game:grid-cols-2");
      expect(
        main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      const shotChart = within(main).getByTestId("wnba-shot-chart");
      const playFeed = within(main).getByTestId("wnba-play-feed");
      const quarter = within(side).getByTestId("wnba-quarter-score-card");
      const winProb = within(side).getByTestId("wnba-game-flow");
      const performers = within(side).getByRole("heading", {
        name: "Top Performers",
      });
      const teamStats = within(side).getByTestId("wnba-team-stats-card");
      const gameInfo = within(side).getByTestId("wnba-game-info");
      expect(side.firstElementChild).toBe(quarter);
      expect(shotChart).toHaveClass("nba-board");
      expect(quarter).toHaveClass("!p-0");
      expect(teamStats).toHaveClass("!p-0");
      for (const [earlier, later] of [
        [shotChart, playFeed],
        [quarter, winProb],
        [winProb, performers],
        [performers, teamStats],
        [teamStats, gameInfo],
      ] as const) {
        expect(
          earlier.compareDocumentPosition(later) &
            Node.DOCUMENT_POSITION_FOLLOWING,
        ).toBeTruthy();
      }
    },
  );
});
