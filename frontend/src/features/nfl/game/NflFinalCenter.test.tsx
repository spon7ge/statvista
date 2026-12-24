import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflFinalCenter } from "./NflFinalCenter";

vi.mock("@/features/nfl/hooks/useNflGameLines", () => ({
  useNflGameLines: () => ({ data: { books: [] }, isPending: false }),
}));

describe("NflFinalCenter", () => {
  it("renders the live summary shell under the final center", () => {
    render(
      <MemoryRouter>
        <NflFinalCenter
          detail={buildNflGameDetailFixture({
            status: "final",
            statusLabel: "Final",
          })}
        />
      </MemoryRouter>,
    );

    expect(screen.getByTestId("nfl-final-center")).toBeInTheDocument();
    expect(screen.queryByTestId("nfl-live-center")).not.toBeInTheDocument();
    expect(screen.getByTestId("nfl-broadcast-header")).toHaveTextContent("Final");

    const summary = screen.getByRole("tabpanel", { name: "Summary" });
    const main = within(summary).getByTestId("nfl-summary-main");
    const side = within(summary).getByTestId("nfl-summary-side");
    expect(
      main.compareDocumentPosition(side) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(within(main).queryByTestId("nfl-field")).not.toBeInTheDocument();
    expect(within(main).getByTestId("nfl-play-feed")).toBeInTheDocument();
    expect(within(side).getByTestId("nfl-quarter-score-card")).toBeInTheDocument();
  });

  it("opens Passing, Rushing, and Receiving on the Boxscore tab", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <NflFinalCenter
          detail={buildNflGameDetailFixture({
            status: "final",
            statusLabel: "Final",
          })}
        />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("tab", { name: "Boxscore" }));
    expect(screen.getByRole("table", { name: "Passing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Rushing" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Receiving" })).toBeInTheDocument();
  });
});
