import { describe, expect, it } from "vitest";
import { pairMatchupColors } from "./pairMatchupColors";

describe("pairMatchupColors", () => {
  it("keeps preferred colors when the two sides are already distinct", () => {
    expect(
      pairMatchupColors({
        away: { preferred: "#E03A3E", options: ["#E03A3E", "#000000"] },
        home: { preferred: "#002B5C", options: ["#002B5C", "#E31837"] },
      }),
    ).toEqual({ away: "#E03A3E", home: "#002B5C" });
  });

  it("switches the Warriors to blue when Lakers and Warriors golds collide", () => {
    expect(
      pairMatchupColors({
        away: { preferred: "#FDB927", options: ["#552583", "#FDB927"] },
        home: { preferred: "#FFC72C", options: ["#1D428A", "#FFC72C"] },
      }),
    ).toEqual({ away: "#FDB927", home: "#1D428A" });
  });

  it("switches the Pistons to blue when Detroit and Chicago reds collide", () => {
    expect(
      pairMatchupColors({
        away: {
          preferred: "#C8102E",
          options: ["#C8102E", "#C8102E", "#1D42BA"],
        },
        home: { preferred: "#CE1141", options: ["#CE1141", "#000000"] },
      }),
    ).toEqual({ away: "#1D42BA", home: "#CE1141" });
  });

  it("keeps Commanders gold and switches Vikings to purple when golds collide", () => {
    expect(
      pairMatchupColors({
        away: { preferred: "#ffb612", options: ["#5a1414", "#ffb612"] },
        home: { preferred: "#ffc62f", options: ["#4f2683", "#ffc62f"] },
      }),
    ).toEqual({ away: "#ffb612", home: "#4f2683" });
  });

  it("keeps the away red and lightens the home black when both teams only have red and black", () => {
    const paired = pairMatchupColors({
      away: { preferred: "#CE1141", options: ["#CE1141", "#000000"] },
      home: { preferred: "#CE1141", options: ["#CE1141", "#000000"] },
    });
    expect(paired.away).toBe("#CE1141");
    expect(paired.home.toLowerCase()).not.toBe("#000000");
    expect(paired.home.toLowerCase()).not.toBe("#ce1141");
  });

  it("does not pick white as a matchup color", () => {
    const paired = pairMatchupColors({
      away: { preferred: "#000000", options: ["#000000", "#FFFFFF"] },
      home: { preferred: "#111111", options: ["#111111", "#FFFFFF"] },
    });
    expect(paired.away.toLowerCase()).not.toBe("#ffffff");
    expect(paired.home.toLowerCase()).not.toBe("#ffffff");
  });
});
