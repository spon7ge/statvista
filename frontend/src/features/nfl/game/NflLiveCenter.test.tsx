import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflLiveCenter } from "./NflLiveCenter";

vi.mock("@/features/nfl/hooks/useNflGameLines", () => ({
  useNflGameLines: () => ({ data: { books: [] }, isPending: false }),
}));

describe("NflLiveCenter", () => {
  it("puts the field and feed on the left and the game rail on the right", () => {
    render(
      <MemoryRouter>
        <NflLiveCenter detail={buildNflGameDetailFixture()} />
      </MemoryRouter>,
    );

    const summary = screen.getByRole("tabpanel", { name: "Summary" });
    const main = within(summary).getByTestId("nfl-summary-main");
    const side = within(summary).getByTestId("nfl-summary-side");
    expect(
      main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    const field = within(main).getByTestId("nfl-field");
    const feed = within(main).getByTestId("nfl-play-feed");
    expect(
      field.compareDocumentPosition(feed) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    const quarter = within(side).getByTestId("nfl-quarter-score-card");
    expect(side.firstElementChild).toBe(quarter);
    const winProb = within(side).getByTestId("wnba-game-flow");
    const performers = within(side).getByRole("heading", {
      name: "Top Performers",
    });
    const teamStats = within(side).getByTestId("nfl-team-stats-card");
    const gameInfo = within(side).getByTestId("nfl-game-info");
    expect(screen.getByTestId("nfl-top-performer-card-pass")).toHaveTextContent(
      "DeVito",
    );
    expect(screen.getByTestId("nfl-top-performer-card-rush")).toHaveTextContent(
      "Walker III",
    );
    expect(screen.getByText(/Head Official/)).toBeInTheDocument();
    for (const [earlier, later] of [
      [quarter, winProb],
      [winProb, screen.getByTestId("nfl-line-tracker")],
      [screen.getByTestId("nfl-line-tracker"), performers],
      [performers, teamStats],
      [teamStats, gameInfo],
    ] as const) {
      expect(
        earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }
  });

  it("opens Passing, Rushing, and Receiving on the Boxscore tab", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <NflLiveCenter detail={buildNflGameDetailFixture()} />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("tab", { name: "Boxscore" }));
    expect(screen.getByRole("table", { name: "Passing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Rushing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Receiving" })).toBeInTheDocument();
  });
});
