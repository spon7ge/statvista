import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflBoxScore } from "./NflBoxScore";

describe("NflBoxScore", () => {
  it("shows away Passing, Rushing, and Receiving first", () => {
    render(<NflBoxScore detail={buildNflGameDetailFixture()} />);

    expect(screen.getByRole("button", { name: "New England Patriots" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    const passing = screen.getByRole("table", { name: "Passing" });
    expect(within(passing).getByText("Tommy DeVito")).toBeInTheDocument();
    expect(within(passing).getByText("C/ATT")).toBeInTheDocument();
    expect(within(passing).getByText("11/17")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Rushing" })).toHaveTextContent(
      "Rhamondre Stevenson",
    );
    expect(screen.getByRole("table", { name: "Receiving" })).toHaveTextContent(
      "Eli Raridon",
    );
    expect(screen.queryByText("Patrick Mahomes")).not.toBeInTheDocument();
  });

  it("switches tables when the home team is selected", async () => {
    const user = userEvent.setup();
    render(<NflBoxScore detail={buildNflGameDetailFixture()} />);

    await user.click(screen.getByRole("button", { name: "Kansas City Chiefs" }));

    expect(screen.getByRole("table", { name: "Passing" })).toHaveTextContent(
      "Patrick Mahomes",
    );
    expect(screen.getByRole("table", { name: "Rushing" })).toHaveTextContent(
      "Kenneth Walker III",
    );
    expect(screen.getByRole("table", { name: "Receiving" })).toHaveTextContent(
      "Travis Kelce",
    );
    expect(screen.queryByText("Tommy DeVito")).not.toBeInTheDocument();
  });

  it("shows unavailable copy when the box score is missing", () => {
    render(
      <NflBoxScore detail={buildNflGameDetailFixture({ boxScore: null })} />,
    );
    expect(screen.getByText("Boxscore unavailable")).toBeInTheDocument();
  });

  it("links box-score names to the NFL profile when the provider is present", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflBoxScore detail={buildNflGameDetailFixture()} />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Tommy DeVito" })).toHaveAttribute(
      "href",
      "/nfl/players/tommy-devito",
    );
  });

  it("leaves box-score names unlinked without the provider", () => {
    render(<NflBoxScore detail={buildNflGameDetailFixture()} />);
    expect(screen.queryByRole("link", { name: "Tommy DeVito" })).toBeNull();
    expect(screen.getByText("Tommy DeVito")).toBeInTheDocument();
  });
});
