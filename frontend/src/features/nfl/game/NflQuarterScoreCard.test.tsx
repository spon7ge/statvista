import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { NflQuarterScoreCard } from "./NflQuarterScoreCard";
import { buildNflGameDetailFixture } from "./testFixtures";

describe("NflQuarterScoreCard", () => {
  it("shows quarters 2-4 on a live game that has only reached the third", () => {
    render(<NflQuarterScoreCard detail={buildNflGameDetailFixture()} />);

    expect(screen.getByTestId("nfl-quarter-score-card")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "1" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "2" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "3" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "4" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Total" })).toBeInTheDocument();
    expect(screen.getAllByText("–")).toHaveLength(2);
  });
});
