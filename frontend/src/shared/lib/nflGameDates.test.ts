import { describe, expect, it } from "vitest";
import {
  defaultNflGameDate,
  formatNflMatchupNavLabel,
  resolveNflGameDate,
  shiftNflGameDate,
} from "./nflGameDates";

const dates = [
  "2026-12-17",
  "2026-12-19",
  "2026-12-20",
  "2026-12-21",
  "2026-12-24",
];

describe("defaultNflGameDate", () => {
  it("uses today when today has games", () => {
    expect(defaultNflGameDate("2026-12-20", dates)).toBe("2026-12-20");
  });

  it("jumps from Tuesday to Thursday when Thursday has a game", () => {
    expect(defaultNflGameDate("2026-12-22", dates)).toBe("2026-12-24");
  });

  it("jumps from Tuesday to Sunday when the week has no Thursday game", () => {
    expect(defaultNflGameDate("2026-12-22", ["2026-12-20", "2026-12-27"])).toBe(
      "2026-12-27",
    );
  });

  it("stays on the last game date after the season", () => {
    expect(defaultNflGameDate("2027-02-16", dates)).toBe("2026-12-24");
  });
});

describe("resolveNflGameDate", () => {
  it("keeps a requested date that has games", () => {
    expect(resolveNflGameDate("2026-12-19", "2026-12-20", dates)).toBe(
      "2026-12-19",
    );
  });

  it("replaces a requested empty day with the default date", () => {
    expect(resolveNflGameDate("2026-12-22", "2026-12-22", dates)).toBe(
      "2026-12-24",
    );
  });
});

describe("shiftNflGameDate", () => {
  it("skips empty days", () => {
    expect(shiftNflGameDate("2026-12-20", dates, -1)).toBe("2026-12-19");
    expect(shiftNflGameDate("2026-12-21", dates, 1)).toBe("2026-12-24");
  });
});

describe("formatNflMatchupNavLabel", () => {
  it("says Today on the current slate date", () => {
    expect(formatNflMatchupNavLabel("2026-12-20", "2026-12-20")).toBe("Today");
  });

  it("shows weekday and date otherwise", () => {
    expect(formatNflMatchupNavLabel("2026-12-24", "2026-12-22")).toBe(
      "Thu, Dec 24",
    );
  });
});
