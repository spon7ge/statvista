import { describe, expect, it } from "vitest";
import { splitOf } from "./playerSplits";

describe("splitOf", () => {
  it("averages the window and counts overs", () => {
    const split = splitOf(
      [
        { pts: 30, min: 36, home_away: "home", opp: "LAL" },
        { pts: 10, min: 20, home_away: "away", opp: "BOS" },
      ],
      20,
      "over",
    );
    expect(split).toEqual({ avg: 20, hits: 1, n: 2 });
  });
});
