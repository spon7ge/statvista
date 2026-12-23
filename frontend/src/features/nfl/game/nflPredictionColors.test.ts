import { describe, expect, it } from "vitest";
import { predictionLineColors } from "./nflPredictionColors";

describe("predictionLineColors", () => {
  it("uses the Texans alternate red when the primary is too dark", () => {
    const colors = predictionLineColors({
      away: { color: "#021018", alternateColor: "#eb0028" },
      home: { color: "#06424d", alternateColor: "#000000" },
    });
    expect(colors.homeDashed).toBe(false);
    expect(colors.awayStroke.toLowerCase()).toBe("#eb0028");
    expect(colors.homeStroke).toBe("#47737b");
  });

  it("dashes 49ers and Chiefs when CIEDE2000 is below 10 and alternates are unusable", () => {
    const colors = predictionLineColors({
      away: { color: "#AA0000", alternateColor: null },
      home: { color: "#E31837", alternateColor: null },
    });
    expect(colors.homeDashed).toBe(true);
    expect(colors.awayStroke).toBe("#bf4040");
    expect(colors.homeStroke).toBe("#e31837");
  });

  it("dashes the home line only when no primary or alternate pair reaches CIEDE2000 10", () => {
    const colors = predictionLineColors({
      away: { color: "#002244", alternateColor: "#002244" },
      home: { color: "#002244", alternateColor: "#002244" },
    });
    expect(colors.homeDashed).toBe(true);
  });

  it("lightens dark primary strokes toward white", () => {
    const colors = predictionLineColors({
      away: { color: "#021018", alternateColor: "#eb0028" },
      home: { color: "#06424d", alternateColor: "#000000" },
    });
    expect(colors.awayStroke).not.toBe("#021018");
    expect(colors.homeStroke).not.toBe("#06424d");
  });

  it("keeps already-distinct light primaries unchanged", () => {
    const colors = predictionLineColors({
      away: { color: "#e31837", alternateColor: "#ffb612" },
      home: { color: "#003594", alternateColor: "#ffffff" },
    });
    expect(colors.awayStroke.toLowerCase()).toBe("#e31837");
    expect(colors.homeDashed).toBe(false);
  });

  it("uses the home alternate when lightened primaries are too close", () => {
    const colors = predictionLineColors({
      away: { color: "#002244", alternateColor: "#002244" },
      home: { color: "#002244", alternateColor: "#eb0028" },
    });
    expect(colors.homeDashed).toBe(false);
    expect(colors.homeStroke.toLowerCase()).toBe("#eb0028");
  });

  it("uses the away alternate when home alternate still fails", () => {
    const colors = predictionLineColors({
      away: { color: "#002244", alternateColor: "#eb0028" },
      home: { color: "#002244", alternateColor: "#002244" },
    });
    expect(colors.homeDashed).toBe(false);
    expect(colors.awayStroke.toLowerCase()).toBe("#eb0028");
  });

  it("skips a null home alternate and tries the away alternate", () => {
    const colors = predictionLineColors({
      away: { color: "#002244", alternateColor: "#eb0028" },
      home: { color: "#002244", alternateColor: null },
    });
    expect(colors.homeDashed).toBe(false);
    expect(colors.awayStroke.toLowerCase()).toBe("#eb0028");
  });

  it("dashes when primaries match and both alternates are null", () => {
    const colors = predictionLineColors({
      away: { color: "#002244", alternateColor: null },
      home: { color: "#002244", alternateColor: null },
    });
    expect(colors.homeDashed).toBe(true);
  });
});
