import { describe, expect, it } from "vitest";
import { boxCloseText, lineMove, playerStat, sideResult, type ClosingOutcome } from "./closingLines";

const columns = ["MIN", "PTS", "REB", "AST", "FG", "3P", "FT"];

function outcome(over: Partial<ClosingOutcome> = {}): ClosingOutcome {
  return {
    book: "prizepicks",
    market_raw: "player_points",
    subject_name: "Jayson Tatum",
    side: "over",
    open: { line: 25.5 },
    closing: { line: 26.5 },
    ...over,
  };
}

describe("closing lines", () => {
  it("marks a final over, a miss, a push, and leaves a live line unmarked", () => {
    const values = ["36", "31", "8", "5", "10-20", "3-8", "8-8"];
    const final = boxCloseText("Jayson Tatum", columns, values, [outcome()], true);
    expect(final.startsWith("PTS 31 / 26.5 ✓")).toBe(true);
    const miss = boxCloseText(
      "Jayson Tatum",
      columns,
      ["36", "20", "8", "5", "10-20", "3-8", "8-8"],
      [outcome()],
      true,
    );
    expect(miss.startsWith("PTS 20 / 26.5 ✗")).toBe(true);
    const push = boxCloseText(
      "Jayson Tatum",
      columns,
      ["36", "26", "8", "5", "10-20", "3-8", "8-8"],
      [outcome({ closing: { line: 26 } })],
      true,
    );
    expect(push.startsWith("PTS 26 / 26 push")).toBe(true);
    const live = boxCloseText("Jayson Tatum", columns, values, [outcome()], false);
    expect(live.startsWith("PTS 31 / 26.5")).toBe(true);
    expect(live.includes("✓")).toBe(false);
    const none = boxCloseText("Jayson Tatum", columns, values, [], true);
    expect(none.startsWith("PTS 31 / —")).toBe(true);
    expect(none.includes("✓")).toBe(false);
  });

  it("shows the open moving up to the close, and a final under as a miss when the stat goes over", () => {
    expect(lineMove(25.5, 26.5)).toBe("25.5 → 26.5 ▲");
    expect(sideResult(31, 26.5, "under")).toBe("miss");
    expect(sideResult(20, 26.5, "under")).toBe("hit");
    expect(sideResult(26, 26, "over")).toBe("push");
  });

  it("reads made threes from the 3P box-score column", () => {
    expect(playerStat(columns, ["36", "31", "8", "5", "10-20", "3-8", "8-8"], "player_threes")).toBe(3);
  });
});
