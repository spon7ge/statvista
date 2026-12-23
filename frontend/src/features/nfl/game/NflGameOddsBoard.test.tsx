import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { NbaOddsBookBoardView } from "@/features/basketball/lib/nbaOddsBoard";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflGameOddsBoard } from "./NflGameOddsBoard";

const detail = buildNflGameDetailFixture({
  status: "scheduled",
  away: {
    id: "34",
    abbrev: "HOU",
    name: "Houston Texans",
    score: null,
    color: "#021018",
    alternateColor: null,
    logoUrl: null,
    record: "5-9",
    last5: "2-3",
  },
  home: {
    id: "21",
    abbrev: "PHI",
    name: "Philadelphia Eagles",
    score: null,
    color: "#06424d",
    alternateColor: null,
    logoUrl: null,
    record: "4-10",
    last5: "2-3",
  },
});

function makeBoard(sportsbook: string): NbaOddsBookBoardView {
  return {
    sportsbook,
    asOf: "2026-08-10T18:00:00Z",
    rows: [
      {
        side: "away",
        money: { kind: "money", price: 165 },
        total: { kind: "total", side: "over", line: 47.5, price: -110 },
        spread: { kind: "spread", line: 3.5, price: -108 },
      },
      {
        side: "home",
        money: { kind: "money", price: -195 },
        total: { kind: "total", side: "under", line: 47.5, price: -110 },
        spread: { kind: "spread", line: -3.5, price: -112 },
      },
    ],
  };
}

describe("NflGameOddsBoard", () => {
  it("shows Odds as of the asOf time in the header without a sportsbook label", () => {
    render(
      <NflGameOddsBoard detail={detail} boards={[makeBoard("pinnacle")]} />,
    );

    const header = screen.getByRole("heading", { name: "Odds" }).parentElement;
    expect(header?.textContent).toMatch(/Odds as of \d{1,2}:\d{2}\s[AP]M/);
    expect(header?.textContent).not.toMatch(/Lines as of/);
    expect(header?.textContent).not.toMatch(/Pinnacle/);
    expect(screen.getByTestId("nfl-odds-book-pinnacle")).toBeInTheDocument();
  });
});
