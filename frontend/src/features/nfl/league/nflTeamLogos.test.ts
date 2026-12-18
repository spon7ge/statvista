import { describe, expect, it } from "vitest";
import { nflTeamLogoUrl } from "./nflTeamLogos";

describe("nflTeamLogoUrl", () => {
  it("uses the NFL ESPN mark, including Rams, Jaguars, and Commanders", () => {
    expect(nflTeamLogoUrl("GB")).toBe(
      "https://a.espncdn.com/i/teamlogos/nfl/500/gb.png",
    );
    expect(nflTeamLogoUrl("la")).toBe(
      "https://a.espncdn.com/i/teamlogos/nfl/500/lar.png",
    );
    expect(nflTeamLogoUrl("JAX")).toBe(
      "https://a.espncdn.com/i/teamlogos/nfl/500/jax.png",
    );
    expect(nflTeamLogoUrl("WAS")).toBe(
      "https://a.espncdn.com/i/teamlogos/nfl/500/was.png",
    );
  });

  it("returns null for an unknown club", () => {
    expect(nflTeamLogoUrl("XYZ")).toBeNull();
    expect(nflTeamLogoUrl("")).toBeNull();
  });
});
