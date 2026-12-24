import { describe, expect, it } from "vitest";
import { brighterTeamColor } from "./brighterTeamColor";

describe("brighterTeamColor", () => {
  it("picks the Texans alternate red over the near-black primary", () => {
    expect(brighterTeamColor("#021018", "#eb0028")).toBe("#eb0028");
  });

  it("keeps the Eagles primary when the alternate is black", () => {
    expect(brighterTeamColor("#06424d", "#000000")).toBe("#06424d");
  });

  it("skips Nets white and uses the next brightest team color", () => {
    expect(brighterTeamColor("#000000", "#FFFFFF")).toBe("#000000");
  });

  it("skips a white primary when the alternate is a team color", () => {
    expect(brighterTeamColor("#FFFFFF", "#CE1141")).toBe("#CE1141");
  });

  it("keeps the primary when the alternate is missing or invalid", () => {
    expect(brighterTeamColor("#0C2340", null)).toBe("#0C2340");
    expect(brighterTeamColor("#0C2340", "navy")).toBe("#0C2340");
  });

  it("keeps the primary when both colors are equally bright", () => {
    expect(brighterTeamColor("#C4CED4", "#C4CED4")).toBe("#C4CED4");
  });
});
