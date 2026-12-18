import { describe, expect, it } from "vitest";
import {
  buildLiveChart,
  nearestSampleIndex,
} from "./liveWinProbabilityChart";

describe("buildLiveChart", () => {
  it("puts away 100% at the top and home 100% at the bottom", () => {
    const top = buildLiveChart(
      [{ period: 1, clock: "12:00", homeWinPct: 0 }],
      "nba",
    );
    const bottom = buildLiveChart(
      [{ period: 1, clock: "12:00", homeWinPct: 100 }],
      "nba",
    );
    expect(top.samples[0].y).toBeLessThan(top.midY);
    expect(bottom.samples[0].y).toBeGreaterThan(bottom.midY);
    expect(top.yTicks.map((tick) => tick.label)).toEqual([
      "100%",
      "75%",
      "50%",
      "75%",
      "100%",
    ]);
  });

  it("keeps a full regulation axis while the game is still in Q1", () => {
    const model = buildLiveChart(
      [{ period: 1, clock: "8:00", homeWinPct: 60 }],
      "wnba",
    );
    expect(model.periods.map((period) => period.label)).toEqual([
      "Q1",
      "Q2",
      "Q3",
      "Q4",
    ]);
    expect(model.unplayedX).not.toBeNull();
    expect(model.unplayedX!).toBeGreaterThan(model.padLeft);
    expect(model.unplayedX!).toBeLessThan(model.padLeft + model.plotWidth);
  });

  it("adds an OT column once the game reaches overtime", () => {
    const model = buildLiveChart(
      [{ period: 5, clock: "5:00", homeWinPct: 55 }],
      "nba",
    );
    expect(model.periods.map((period) => period.label)).toEqual([
      "Q1",
      "Q2",
      "Q3",
      "Q4",
      "OT",
    ]);
  });

  it("drops the unplayed shade when regulation has elapsed", () => {
    const model = buildLiveChart(
      [{ period: 4, clock: "0:00", homeWinPct: 80 }],
      "nba",
    );
    expect(model.unplayedX).toBeNull();
  });

  it("places the same clock later in an NBA quarter than a WNBA quarter", () => {
    const point = [{ period: 1, clock: "6:00", homeWinPct: 50 }];
    const nba = buildLiveChart(point, "nba");
    const wnba = buildLiveChart(point, "wnba");
    expect(nba.samples[0].x).toBeGreaterThan(wnba.samples[0].x);
  });

  it("fills only the band between the series and the 50% line", () => {
    const model = buildLiveChart(
      [
        { period: 1, clock: "12:00", homeWinPct: 40 },
        { period: 1, clock: "0:00", homeWinPct: 30 },
      ],
      "nba",
    );
    const [start, end] = model.samples;
    expect(model.areas.homeFill).toBe("");
    expect(model.areas.awayFill).toBe(
      `M${start.x} ${start.y} L${end.x} ${end.y} L${end.x} ${model.midY} L${start.x} ${model.midY} Z`,
    );
  });

  it("splits the fill when the series crosses 50%", () => {
    const model = buildLiveChart(
      [
        { period: 1, clock: "12:00", homeWinPct: 40 },
        { period: 2, clock: "0:00", homeWinPct: 70 },
      ],
      "nba",
    );
    expect(model.areas.awayFill).not.toBe("");
    expect(model.areas.homeFill).not.toBe("");
    expect(model.areas.awayFill).toContain(`${model.midY}`);
    expect(model.areas.homeFill).toContain(`${model.midY}`);
    expect(model.areas.awayStroke).not.toBe("");
    expect(model.areas.homeStroke).not.toBe("");
  });
});

describe("nearestSampleIndex", () => {
  it("picks the sample closest to the pointer in chart space", () => {
    const model = buildLiveChart(
      [
        { period: 1, clock: "10:00", homeWinPct: 40 },
        { period: 3, clock: "0:00", homeWinPct: 70 },
      ],
      "nba",
    );
    const rect = { left: 0, width: model.width };
    expect(nearestSampleIndex(model.samples[0].x, rect, model.samples)).toBe(0);
    expect(nearestSampleIndex(model.samples[1].x, rect, model.samples)).toBe(1);
  });
});
