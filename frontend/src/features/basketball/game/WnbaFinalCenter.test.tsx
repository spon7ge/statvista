import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { WnbaFinalCenter } from "./WnbaFinalCenter";

const boxScoreFixture = {
  columns: ["MIN", "PTS"],
  away: [
    {
      name: "Kayla Thornton",
      didNotPlay: false,
      values: ["25", "6"],
    },
  ],
  home: [
    {
      name: "Alyssa Thomas",
      didNotPlay: false,
      values: ["30", "12"],
    },
  ],
};

describe("WnbaFinalCenter", () => {
  it("renders summary with play feed and shot chart under final center", () => {
    render(
      <WnbaFinalCenter
        detail={buildGameDetailFixture({ status: "final", statusLabel: "Final" })}
      />,
    );

    expect(screen.getByTestId("wnba-final-center")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-broadcast-header")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-play-feed")).toBeInTheDocument();
    expect(screen.getByText("Shot chart")).toBeInTheDocument();
  });

  it("orders the summary rail and switches to BoxScore on Boxscore tab", async () => {
    const user = userEvent.setup();
    render(
      <WnbaFinalCenter
        detail={buildGameDetailFixture({
          status: "final",
          statusLabel: "Final",
          boxScore: boxScoreFixture,
        })}
      />,
    );

    const summary = screen.getByRole("tabpanel", { name: /summary/i });
    expect(summary).toHaveClass("lg:grid-cols-2");

    const main = within(summary).getByTestId("wnba-summary-main");
    const side = within(summary).getByTestId("wnba-summary-side");
    expect(
      main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    const shotChart = within(main).getByTestId("wnba-shot-chart");
    const playFeed = within(main).getByTestId("wnba-play-feed");
    const quarter = within(side).getByTestId("wnba-quarter-score-card");
    const winProb = within(side).getByTestId("wnba-game-flow");
    const performers = within(side).getByRole("heading", { name: "Top Performers" });
    const teamStats = within(side).getByTestId("wnba-team-stats-card");
    const gameInfo = within(side).getByTestId("wnba-game-info");

    expect(within(winProb).getByTestId("wp-live-status")).toHaveTextContent("Final");
    expect(within(side).getByTestId("wnba-top-performer-card-pts")).toHaveTextContent(
      "Thomas",
    );
    for (const [earlier, later] of [
      [shotChart, playFeed],
      [quarter, winProb],
      [winProb, performers],
      [performers, teamStats],
      [teamStats, gameInfo],
    ] as const) {
      expect(
        earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }

    expect(screen.queryByText("Kayla Thornton")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-player-of-the-game")).not.toBeInTheDocument();
    expect(screen.queryByTestId("mlb-pitch-zone")).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /boxscore/i }));

    expect(screen.getByText("Kayla Thornton")).toBeInTheDocument();
    expect(screen.queryByTestId("wnba-play-feed")).not.toBeInTheDocument();
    expect(screen.queryByTestId("wnba-shot-chart")).not.toBeInTheDocument();
  });
});
