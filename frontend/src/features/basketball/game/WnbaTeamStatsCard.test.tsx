import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { buildGameDetailFixture, detail } from "../lib/testFixtures";
import { WnbaTeamStatsCard } from "./WnbaTeamStatsCard";

describe("WnbaTeamStatsCard", () => {
  it("renders winProbability teamStats rows", () => {
    const withStats = buildGameDetailFixture();
    render(<WnbaTeamStatsCard detail={withStats} />);

    expect(screen.getByTestId("wnba-team-stats-card")).toBeInTheDocument();
    expect(screen.getByText("Team Stats")).toBeInTheDocument();
    expect(screen.getByText("FG%")).toBeInTheDocument();
    expect(screen.getByText("14-34(41%)")).toBeInTheDocument();
    expect(screen.getByText("18-37(49%)")).toBeInTheDocument();
    expect(screen.getByText("3P%")).toBeInTheDocument();
    expect(screen.getByText("5-14(36%)")).toBeInTheDocument();
    expect(screen.getByText("4-13(31%)")).toBeInTheDocument();
    expect(screen.getByText("FT%")).toBeInTheDocument();
    expect(screen.getByText("11-14(79%)")).toBeInTheDocument();
    expect(screen.getByText("14-19(74%)")).toBeInTheDocument();
  });

  it("highlights the leading value with a team-color pill", () => {
    const withStats = buildGameDetailFixture();
    render(<WnbaTeamStatsCard detail={withStats} />);

    const pill = screen.getByLabelText("FG% home leader");
    expect(pill).toHaveTextContent("18-37(49%)");
    expect(pill).toHaveClass("rounded-full");
    expect(pill).toHaveStyle({
      backgroundColor: withStats.home.color,
    });
    expect(
      screen.queryByLabelText("FG% away leader"),
    ).not.toBeInTheDocument();
  });

  it("returns null when winProbability is missing", () => {
    const { container } = render(
      <WnbaTeamStatsCard detail={{ ...detail, winProbability: null }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
