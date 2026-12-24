import { describe, expect, it } from "vitest";
import {
  formatNflStat,
  headerStatCells,
  headerStatValue,
  lastFiveStatCells,
  overviewStatCells,
  positionStatLabels,
} from "./nflPlayerStats";

describe("nflPlayerStats", () => {
  it("includes QB passing labels", () => {
    const labels = positionStatLabels("qb");
    expect(labels).toEqual(expect.arrayContaining(["CMP", "RTG"]));
  });

  it("includes WR receiving labels", () => {
    const labels = positionStatLabels("wr");
    expect(labels).toEqual(expect.arrayContaining(["REC", "TGT"]));
  });

  it("adds QB rushing extras only when the sample has rushing attempts", () => {
    const pocket = overviewStatCells("qb", {
      cmp: 20,
      att: 30,
      rush_att: null,
    });
    expect(pocket.map((cell) => cell.key)).not.toContain("rush_att");
    const dual = overviewStatCells("qb", {
      cmp: 20,
      att: 30,
      rush_att: 3,
      rush_yds: 12,
      rush_td: 0,
    });
    expect(dual.map((cell) => cell.label)).toEqual(
      expect.arrayContaining(["CMP", "YDS", "RTG"]),
    );
    expect(dual.filter((cell) => cell.key.startsWith("rush_")).map((cell) => cell.label)).toEqual([
      "ATT",
      "YDS",
      "TD",
    ]);
  });

  it("uses the spec last-five columns", () => {
    expect(lastFiveStatCells("qb").map((cell) => cell.label)).toEqual([
      "CMP",
      "YDS",
      "TD",
      "INT",
    ]);
    expect(lastFiveStatCells("wr").map((cell) => cell.label)).toEqual([
      "REC",
      "YDS",
      "TD",
      "TGT",
    ]);
    expect(lastFiveStatCells("rb").map((cell) => cell.label)).toEqual([
      "ATT",
      "YDS",
      "TD",
      "REC",
    ]);
  });

  it("includes GP on punter and returner overview sets", () => {
    expect(
      overviewStatCells("p", {
        gp: 16,
        punts: 70,
        punt_yds: 3200,
        avg: 45.7,
        lng: 62,
      }).map((cell) => cell.label),
    ).toEqual(["GP", "Punts", "YDS", "AVG", "LNG"]);
    expect(
      overviewStatCells("ret", {
        gp: 16,
        ret: 40,
        ret_yds: 900,
        ret_td: 1,
      }).map((cell) => cell.label),
    ).toEqual(["GP", "RET", "YDS", "TD"]);
  });

  it("keeps GP on a punter sample when every punt field is missing", () => {
    const cells = overviewStatCells("p", {
      gp: 16,
      punts: null,
      punt_yds: null,
      avg: null,
      lng: null,
    });
    expect(cells.map((cell) => cell.label)).toEqual([
      "GP",
      "Punts",
      "YDS",
      "AVG",
      "LNG",
    ]);
    expect(cells.length).toBeGreaterThan(0);
  });

  it("keeps last five on the spec punter and returner columns", () => {
    expect(
      lastFiveStatCells("p", {
        punts: 4,
        punt_yds: 180,
        avg: 45.0,
        lng: 52,
      }).map((cell) => cell.label),
    ).toEqual(["Punts", "YDS", "AVG", "LNG"]);
    expect(lastFiveStatCells("ret").map((cell) => cell.label)).toEqual([
      "RET",
      "YDS",
      "TD",
    ]);
  });

  it("picks three position header stats", () => {
    expect(headerStatCells("qb").map((cell) => cell.label)).toEqual([
      "YDS/G",
      "TD/G",
      "RTG",
    ]);
    expect(headerStatCells("wr").map((cell) => cell.label)).toEqual([
      "REC/G",
      "YDS/G",
      "TD/G",
    ]);
    expect(headerStatCells("rb").map((cell) => cell.label)).toEqual([
      "YDS/G",
      "TD/G",
      "AVG",
    ]);
    expect(headerStatCells("def").map((cell) => cell.label)).toEqual([
      "COMB/G",
      "SACK/G",
      "INT/G",
    ]);
    expect(headerStatCells("other")).toEqual([]);
  });

  it("turns counting header stats into per-game averages", () => {
    const yds = headerStatCells("qb")[0];
    const rtg = headerStatCells("qb")[2];
    expect(headerStatValue({ gp: 16, pass_yds: 3600, rtg: 98.4 }, yds)).toBe(225);
    expect(headerStatValue({ gp: 16, pass_yds: 3600, rtg: 98.4 }, rtg)).toBe(98.4);
    expect(headerStatValue({ gp: 0, pass_yds: 3600 }, yds)).toBeNull();
    expect(headerStatValue({ gp: 16, pass_yds: null }, yds)).toBeNull();
  });

  it("formats missing values as an em dash and rates to one decimal", () => {
    expect(formatNflStat(null, "count")).toBe("—");
    expect(formatNflStat(undefined, "rate")).toBe("—");
    expect(formatNflStat(66.66, "rate")).toBe("66.7");
    expect(formatNflStat(98, "rate")).toBe("98.0");
    expect(formatNflStat(310, "count")).toBe("310");
  });
});
