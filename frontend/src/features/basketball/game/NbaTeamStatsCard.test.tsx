import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { NbaTeamStatsCard } from "./NbaTeamStatsCard";

describe("NbaTeamStatsCard", () => {
  it("uses dark text on a San Antonio leader pill and light text on a dark team pill", () => {
    const detail = buildGameDetailFixture({
      league: "nba",
      away: {
        id: "sas",
        abbrev: "SAS",
        name: "San Antonio Spurs",
        score: 108,
        record: null,
        last10: null,
        color: "#C4CED4",
        logoUrl: null,
      },
      home: {
        id: "chi",
        abbrev: "CHI",
        name: "Chicago Bulls",
        score: 101,
        record: null,
        last10: null,
        color: "#CE1141",
        logoUrl: null,
      },
      winProbability: {
        summary: "Spurs lead",
        timeline: [],
        teamStats: [
          {
            key: "field_goal_pct",
            label: "FG%",
            awayValue: 52,
            homeValue: 44,
            awayDisplay: "42-81(52%)",
            homeDisplay: "38-86(44%)",
          },
          {
            key: "rebounds",
            label: "Rebounds",
            awayValue: 30,
            homeValue: 38,
          },
        ],
      },
    });

    render(<NbaTeamStatsCard detail={detail} />);

    const spurs = screen.getByLabelText("FG% away leader");
    expect(spurs).toHaveTextContent("42-81(52%)");
    expect(spurs).toHaveStyle({ backgroundColor: "#C4CED4" });
    expect(spurs).toHaveClass("text-c1");

    const bulls = screen.getByLabelText("Rebounds home leader");
    expect(bulls).toHaveStyle({ backgroundColor: "#CE1141" });
    expect(bulls).toHaveClass("text-c3");
  });
});
