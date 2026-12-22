import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflTeamStatsCard } from "./NflTeamStatsCard";

describe("NflTeamStatsCard", () => {
  it("highlights numeric leaders and leaves display-only rows unmarked", () => {
    render(<NflTeamStatsCard detail={buildNflGameDetailFixture()} />);

    expect(screen.getByLabelText("Total Yards away leader")).toHaveTextContent(
      "199",
    );
    expect(screen.getByLabelText("Turnovers home leader")).toHaveTextContent("0");
    expect(screen.queryByLabelText(/Comp\/Att .* leader/)).not.toBeInTheDocument();
    expect(screen.getByText("11/17")).toBeInTheDocument();
    expect(screen.getByText("7/15")).toBeInTheDocument();
  });

  it("hides the card when team stats are missing", () => {
    const { container } = render(
      <NflTeamStatsCard detail={buildNflGameDetailFixture({ teamStats: [] })} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
