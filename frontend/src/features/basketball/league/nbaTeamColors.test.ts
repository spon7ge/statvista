import { describe, expect, it } from "vitest";

import {
  gamesNbaTeamColor,
  nbaTeamSecondaryColor,
  resolveNbaTeamColor,
} from "./nbaTeamColors";

describe("resolveNbaTeamColor", () => {
  it("uses Hornets teal as the Charlotte display color", () => {
    expect(resolveNbaTeamColor("CHA", "#1D1160")).toBe("#00788C");
  });

  it("keeps Suns purple so Charlotte and Phoenix stay distinct", () => {
    expect(resolveNbaTeamColor("PHX", "#E56020")).toBe("#1D1160");
  });
});

describe("gamesNbaTeamColor", () => {
  it("keeps Hornets teal on dark game marks", () => {
    expect(gamesNbaTeamColor("CHA", "rgba(255,255,255,0.5)")).toBe("#00788C");
  });
});

describe("nbaTeamSecondaryColor", () => {
  it("keeps Hornets purple as the alternate slab color", () => {
    expect(nbaTeamSecondaryColor("CHA")).toBe("#1D1160");
  });
});
