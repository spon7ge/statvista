import { describe, expect, it } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { selectNflTopPerformers } from "./selectNflTopPerformers";

describe("selectNflTopPerformers", () => {
  it("picks pass, rush, receiving, and scrimmage touchdown leaders", () => {
    const cards = selectNflTopPerformers(buildNflGameDetailFixture());

    expect(cards.map((card) => card.key)).toEqual([
      "pass",
      "rush",
      "rec",
      "scrimTd",
    ]);
    expect(cards[0]).toMatchObject({
      label: "Pass Yds",
      value: "130",
      name: "Tommy DeVito",
      lastName: "DeVito",
      side: "away",
    });
    expect(cards[1]).toMatchObject({
      label: "Rush Yds",
      value: "109",
      name: "Kenneth Walker III",
      lastName: "Walker",
      side: "home",
    });
    expect(cards[2]).toMatchObject({
      label: "Rec Yds",
      value: "61",
      name: "Eli Raridon",
      lastName: "Raridon",
      side: "away",
    });
    expect(cards[3]).toMatchObject({
      label: "Scrim TD",
      value: "2",
      name: "Kenneth Walker III",
      lastName: "Walker",
      side: "home",
    });
  });

  it("uses the last name when the player has a generation suffix", () => {
    const detail = buildNflGameDetailFixture();
    detail.boxScore!.away[0]!.athletes[0]!.name = "Will Anderson Jr.";

    const pass = selectNflTopPerformers(detail).find((card) => card.key === "pass");
    expect(pass).toMatchObject({
      name: "Will Anderson Jr.",
      lastName: "Anderson",
    });
  });

  it("gives a tie to the home player", () => {
    const detail = buildNflGameDetailFixture();
    detail.boxScore!.away[0]!.athletes[0]!.stats[1] = "66";

    const pass = selectNflTopPerformers(detail).find((card) => card.key === "pass");
    expect(pass).toMatchObject({
      name: "Patrick Mahomes",
      lastName: "Mahomes",
      side: "home",
      value: "66",
    });
  });

  it("returns no cards when the box score has no skill stats", () => {
    expect(
      selectNflTopPerformers(buildNflGameDetailFixture({ boxScore: null })),
    ).toEqual([]);
  });
});
