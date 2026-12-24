import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildGameDetailFixture } from "../../lib/testFixtures";
import { LineScore } from "./LineScore";

describe("LineScore", () => {
  it("renders an overtime column from the server line score", () => {
    render(
      <LineScore
        detail={buildGameDetailFixture({
          league: "nba",
          status: "final",
          away: {
            ...buildGameDetailFixture().away,
            score: 114,
          },
          home: {
            ...buildGameDetailFixture().home,
            score: 110,
          },
          lineScore: {
            periods: ["1", "2", "3", "4", "OT"],
            away: [28, 30, 22, 26, 8],
            home: [24, 27, 31, 25, 3],
          },
          plays: [],
        })}
      />,
    );
    expect(screen.getByRole("columnheader", { name: "OT" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Total" })).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "T" })).not.toBeInTheDocument();
    expect(screen.getByText("114")).toBeInTheDocument();
    expect(screen.queryByText("5")).not.toBeInTheDocument();
  });

  it("shows quarters 2-4 on a live game that has only played the first", () => {
    render(
      <LineScore
        detail={buildGameDetailFixture({
          league: "nba",
          status: "live",
          lineScore: {
            periods: ["1"],
            away: [28],
            home: [24],
          },
          plays: [],
        })}
      />,
    );
    expect(screen.getByRole("columnheader", { name: "1" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "2" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "3" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "4" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Total" })).toBeInTheDocument();
    expect(screen.getAllByText("–").length).toBeGreaterThanOrEqual(6);
  });

  it("falls back to play-derived quarters when the server line is missing", () => {
    const detail = buildGameDetailFixture({
      league: "nba",
      lineScore: null,
      plays: [
        {
          id: "p2",
          teamId: "home1",
          period: 1,
          clock: "8:00",
          text: "home layup",
          scoring: true,
          awayScore: 2,
          homeScore: 2,
          shooting: true,
        },
        {
          id: "p1",
          teamId: "away1",
          period: 1,
          clock: "10:00",
          text: "away jumper",
          scoring: true,
          awayScore: 2,
          homeScore: 0,
          shooting: true,
        },
      ],
    });
    render(<LineScore detail={detail} />);
    expect(screen.getByRole("columnheader", { name: "1" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "2" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "3" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "4" })).toBeInTheDocument();
    expect(screen.getAllByText("2").length).toBeGreaterThan(0);
  });
});
