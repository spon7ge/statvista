import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflTeamStatsCard } from "./NflTeamStatsCard";

describe("NflTeamStatsCard", () => {
  it("highlights numeric leaders and leaves display-only rows unmarked", () => {
    render(<NflTeamStatsCard detail={buildNflGameDetailFixture()} />);

    expect(screen.getByLabelText("Total yards away leader")).toHaveTextContent(
      "199",
    );
    expect(screen.getByLabelText("Turnovers home leader")).toHaveTextContent("0");
    expect(screen.getByText("Total yards")).toBeInTheDocument();
    expect(screen.getByText("Passing yards")).toBeInTheDocument();
    expect(screen.getByText("Rushing yards")).toBeInTheDocument();
    expect(screen.getByText("First downs")).toBeInTheDocument();
    expect(screen.getByText("3rd down")).toBeInTheDocument();
    expect(screen.getByText("Time of poss.")).toBeInTheDocument();
    expect(screen.getByText("6/10")).toBeInTheDocument();
    expect(screen.getByText("5–30")).toBeInTheDocument();
    expect(screen.queryByText("Comp/Att")).not.toBeInTheDocument();
    expect(screen.queryByText("Red Zone")).not.toBeInTheDocument();
  });

  it("hides the card when team stats are missing", () => {
    const { container } = render(
      <NflTeamStatsCard detail={buildNflGameDetailFixture({ teamStats: [] })} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
