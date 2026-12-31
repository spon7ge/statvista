import { describe, expect, it } from "vitest";
import phiSecondaryLogo from "@/assets/nba-philadelphia-76ers-secondary.png";
import { nbaTeamLogoUrl } from "./nbaTeamLogos";

describe("nbaTeamLogoUrl", () => {
  it("uses the circular 76ers mark for PHI", () => {
    expect(nbaTeamLogoUrl("PHI")).toBe(phiSecondaryLogo);
    expect(nbaTeamLogoUrl("phi")).toBe(phiSecondaryLogo);
  });

  it("maps other teams to ESPN CDN logos", () => {
    expect(nbaTeamLogoUrl("HOU")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/hou.png",
    );
    expect(nbaTeamLogoUrl("GSW")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/gs.png",
    );
  });

  it("maps ESPN roster abbrevs that differ from stats tricodes", () => {
    expect(nbaTeamLogoUrl("NO")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/no.png",
    );
    expect(nbaTeamLogoUrl("NY")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/ny.png",
    );
    expect(nbaTeamLogoUrl("GS")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/gs.png",
    );
    expect(nbaTeamLogoUrl("SA")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/sa.png",
    );
    expect(nbaTeamLogoUrl("UTAH")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/utah.png",
    );
    expect(nbaTeamLogoUrl("WSH")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/wsh.png",
    );
    expect(nbaTeamLogoUrl("PHO")).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500/phx.png",
    );
  });

  it("returns null for unknown abbrevs", () => {
    expect(nbaTeamLogoUrl("XYZ")).toBeNull();
    expect(nbaTeamLogoUrl("")).toBeNull();
  });
});
