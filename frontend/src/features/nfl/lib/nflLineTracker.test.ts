import { describe, expect, it } from "vitest";
import { buildLineTracker, nflPace, type TrackerBookLines } from "./nflLineTracker";

function lines(overrides: Partial<TrackerBookLines> = {}): TrackerBookLines {
  return {
    sportsbook: "draftkings",
    homeSpread: -3.5,
    awaySpread: 3.5,
    total: 42.5,
    homeMoney: -162,
    awayMoney: 136,
    ...overrides,
  };
}

describe("nflPace", () => {
  it("hides pace before 6:00 has been played", () => {
    expect(nflPace({ scored: 7, period: 1, clock: "10:00" })).toBeNull();
  });

  it("hides pace in overtime", () => {
    expect(nflPace({ scored: 27, period: 5, clock: "8:00" })).toBeNull();
  });

  it("projects a 60-minute scoring pace after 6:00", () => {
    expect(nflPace({ scored: 7, period: 1, clock: "9:00" })).toBe(70);
  });
});

describe("buildLineTracker", () => {
  it("uses NFL elapsed time for the live total", () => {
    const model = buildLineTracker({
      away: "HOU",
      home: "PHI",
      status: "live",
      awayScore: 3,
      homeScore: 4,
      period: 1,
      clock: "9:00",
      lines: lines(),
      league: "nfl",
    });
    expect(model.total?.right).toBe("On pace for 70");
  });
});
