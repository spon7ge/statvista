import { describe, expect, it } from "vitest";
import {
  bestPriceKeys,
  buildLineTracker,
  easternDateFromKickoff,
  openingCaption,
  pickTrackerBook,
  type TrackerBookLines,
} from "./nbaLineTracker";

const teams = { away: "GSW", home: "MIL" };

function lines(overrides: Partial<TrackerBookLines> = {}): TrackerBookLines {
  return {
    sportsbook: "draftkings",
    homeSpread: -3.5,
    awaySpread: 3.5,
    total: 228.5,
    homeMoney: -162,
    awayMoney: 136,
    ...overrides,
  };
}

describe("easternDateFromKickoff", () => {
  it("uses the Eastern date so a 1am UTC tip still asks for the previous day", () => {
    expect(easternDateFromKickoff("2026-12-25T01:00:00Z")).toBe("2026-12-24");
  });
});

describe("bestPriceKeys", () => {
  it("picks the higher spread, then the better price on a tie", () => {
    const keys = bestPriceKeys("spread", [
      { book: "dk", line: 3.5, price: -110 },
      { book: "fd", line: 4, price: -115 },
      { book: "mgm", line: 4, price: -108 },
    ]);
    expect(keys).toEqual(["mgm"]);
  });

  it("highlights every tied spread cell", () => {
    const keys = bestPriceKeys("spread", [
      { book: "dk", line: 3.5, price: -110 },
      { book: "fd", line: 3.5, price: -110 },
      { book: "pin", line: 3, price: -105 },
    ]);
    expect(keys.sort()).toEqual(["dk", "fd"]);
  });

  it("picks the lowest total for the over and the highest for the under", () => {
    expect(
      bestPriceKeys("total-over", [
        { book: "dk", line: 228.5, price: -110 },
        { book: "fd", line: 227.5, price: -115 },
      ]),
    ).toEqual(["fd"]);
    expect(
      bestPriceKeys("total-under", [
        { book: "dk", line: 228.5, price: -110 },
        { book: "fd", line: 229.5, price: -108 },
      ]),
    ).toEqual(["fd"]);
  });

  it("picks the highest moneyline payout", () => {
    expect(
      bestPriceKeys("money", [
        { book: "dk", line: null, price: -110 },
        { book: "fd", line: null, price: -105 },
        { book: "pin", line: null, price: 120 },
      ]),
    ).toEqual(["pin"]);
  });

  it("highlights nothing when only one book has the market", () => {
    expect(
      bestPriceKeys("spread", [{ book: "dk", line: 3.5, price: -110 }]),
    ).toEqual([]);
  });

  it("does not let a cell without a price win", () => {
    expect(
      bestPriceKeys("spread", [
        { book: "dk", line: 4.5, price: null },
        { book: "fd", line: 3.5, price: -110 },
        { book: "pin", line: 3, price: -108 },
      ]),
    ).toEqual(["fd"]);
  });
});

describe("openingCaption", () => {
  it("shows the opening line when the line moved", () => {
    expect(openingCaption({ line: 3.5, price: -110 }, { line: 2.5, price: -110 })).toBe(
      "from +2.5",
    );
  });

  it("shows the opening price when only the price moved", () => {
    expect(openingCaption({ line: 3.5, price: -110 }, { line: 3.5, price: -105 })).toBe(
      "from -105",
    );
  });

  it("shows nothing when neither the line nor the price moved", () => {
    expect(openingCaption({ line: 3.5, price: -110 }, { line: 3.5, price: -110 })).toBe(
      null,
    );
  });
});

describe("pickTrackerBook", () => {
  it("prefers the first listed book that has spread, total, and moneyline", () => {
    const picked = pickTrackerBook([
      lines({ sportsbook: "fanduel" }),
      lines({ sportsbook: "pinnacle" }),
      lines({ sportsbook: "draftkings", total: null }),
    ]);
    expect(picked?.sportsbook).toBe("pinnacle");
  });

  it("falls back to the book with the most markets", () => {
    const picked = pickTrackerBook([
      lines({ sportsbook: "bovada", total: null, homeMoney: null, awayMoney: null }),
      lines({
        sportsbook: "fliff",
        homeMoney: null,
        awayMoney: null,
      }),
    ]);
    expect(picked?.sportsbook).toBe("fliff");
  });
});

describe("buildLineTracker", () => {
  it("labels a home favorite and covering margin while live", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 80,
      homeScore: 86,
      period: 3,
      clock: "6:00",
      lines: lines(),
    });
    expect(model.spread?.left).toBe("MIL -3.5");
    expect(model.spread?.right).toBe("MIL covering by 2.5");
    expect(model.money?.left).toBe("MIL -162");
    expect(model.money?.right).toBe("MIL ahead by 6");
    expect(model.money?.underdog).toBe("GSW +136 to win");
  });

  it("labels an away favorite", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 90,
      homeScore: 84,
      period: 3,
      clock: "4:00",
      lines: lines({ homeSpread: 4.5, awaySpread: -4.5, homeMoney: 150, awayMoney: -170 }),
    });
    expect(model.spread?.left).toBe("GSW -4.5");
    expect(model.money?.left).toBe("GSW -170");
    expect(model.spread?.right).toBe("GSW covering by 1.5");
  });

  it("uses Pick'em at a zero spread", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 50,
      homeScore: 50,
      period: 2,
      clock: "8:00",
      lines: lines({ homeSpread: 0, awaySpread: 0 }),
    });
    expect(model.spread?.left).toBe("Pick'em");
    expect(model.spread?.right).toBe("Right on the number");
  });

  it("says the away team is covering when cover is negative", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 88,
      homeScore: 84,
      period: 3,
      clock: "2:00",
      lines: lines(),
    });
    expect(model.spread?.right).toBe("GSW covering by 7.5");
  });

  it("reports a push on the spread and total when the game is final", () => {
    const model = buildLineTracker({
      ...teams,
      status: "final",
      awayScore: 110,
      homeScore: 114,
      period: 4,
      clock: "0:00",
      lines: lines({ homeSpread: -4, awaySpread: 4, total: 224 }),
    });
    expect(model.spread?.right).toBe("Push");
    expect(model.total?.right).toBe("Push");
    expect(model.money?.right).toBe("MIL won by 4");
  });

  it("says Tied when the live score is level", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 70,
      homeScore: 70,
      period: 3,
      clock: "10:00",
      lines: lines(),
    });
    expect(model.money?.right).toBe("Tied");
  });

  it("says Over has hit once the live total is passed", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 120,
      homeScore: 110,
      period: 4,
      clock: "8:00",
      lines: lines(),
    });
    expect(model.total?.right).toBe("Over has hit");
    expect(model.total?.moreToGo).toBeNull();
  });

  it("hides pace before 6:00 has been played and in overtime", () => {
    const early = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 8,
      homeScore: 10,
      period: 1,
      clock: "7:00",
      lines: lines(),
    });
    expect(early.pace).toBeNull();
    expect(early.total?.right).toBe("18 scored");

    const overtime = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 110,
      homeScore: 108,
      period: 5,
      clock: "3:00",
      lines: lines({ total: 228.5 }),
    });
    expect(overtime.pace).toBeNull();
  });

  it("shows pace after 6:00 of regulation", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 78,
      homeScore: 84,
      period: 3,
      clock: "6:00",
      lines: lines(),
    });
    // 30:00 elapsed, 162 scored → round(162 / 1800 * 2880) = 259
    expect(model.pace).toBe(259);
    expect(model.total?.right).toBe("On pace for 259");
    expect(model.total?.moreToGo).toBe("67 more to go over");
  });

  it("clamps the spread dot at 20", () => {
    const model = buildLineTracker({
      ...teams,
      status: "live",
      awayScore: 70,
      homeScore: 100,
      period: 3,
      clock: "1:00",
      lines: lines(),
    });
    expect(model.spread?.margin).toBe(30);
    expect(model.spread?.dot).toBe(20);
  });

  it("covers by the home team in the final copy", () => {
    const model = buildLineTracker({
      ...teams,
      status: "final",
      awayScore: 108,
      homeScore: 114,
      period: 4,
      clock: "0:00",
      lines: lines(),
    });
    expect(model.spread?.right).toBe("MIL covered by 2.5");
    expect(model.total?.right).toBe("Under by 6.5");
  });
});
