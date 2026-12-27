import { describe, expect, it } from "vitest";
import {
  formatKalshiChartStatus,
  formatKalshiHoverTime,
  nearestKalshiPointIndex,
} from "./kalshiChartHover";

const geometry = { width: 640, padLeft: 78, padRight: 10 };
const rect = { left: 0, width: 640 };

describe("nearestKalshiPointIndex", () => {
  const points = [
    { ts: 1_000 },
    { ts: 1_600 },
    { ts: 4_600 },
  ];

  it("returns 0 for an empty or single-point series", () => {
    expect(nearestKalshiPointIndex(200, rect, [], geometry)).toBe(0);
    expect(nearestKalshiPointIndex(200, rect, [{ ts: 1 }], geometry)).toBe(0);
  });

  it("snaps to the nearest timestamp rather than even index spacing", () => {
    // Plot runs from x=78 to x=630. The middle point is 600s into a 3600s span.
    expect(nearestKalshiPointIndex(78, rect, points, geometry)).toBe(0);
    expect(nearestKalshiPointIndex(170, rect, points, geometry)).toBe(1);
    expect(nearestKalshiPointIndex(630, rect, points, geometry)).toBe(2);
  });

  it("clamps pointer positions outside the plot", () => {
    expect(nearestKalshiPointIndex(0, rect, points, geometry)).toBe(0);
    expect(nearestKalshiPointIndex(640, rect, points, geometry)).toBe(2);
  });
});

describe("formatKalshiHoverTime", () => {
  it("includes the date when the point is not today", () => {
    const ts = 1_766_000_000;
    const now = new Date(2026, 11, 23, 12, 0, 0);
    expect(formatKalshiHoverTime(ts, now)).toBe("Dec 17, 11:33 AM");
  });

  it("shows only the time when the point is today", () => {
    const ts = 1_766_000_000;
    const now = new Date(2025, 11, 17, 18, 0, 0);
    expect(formatKalshiHoverTime(ts, now)).toBe("11:33 AM");
  });
});

describe("formatKalshiChartStatus", () => {
  it("shows the game clock on a live chart", () => {
    expect(
      formatKalshiChartStatus({
        inspecting: false,
        ts: 1_766_000_000,
        clock: "Q2 8:12",
        liveChart: true,
      }),
    ).toBe("Q2 8:12");
  });

  it("keeps wall-clock hover time on a pregame chart", () => {
    const ts = 1_766_000_000;
    expect(
      formatKalshiChartStatus({
        inspecting: true,
        ts,
        clock: "Q2 8:12",
        liveChart: false,
      }),
    ).toBe(formatKalshiHoverTime(ts));
  });
});
