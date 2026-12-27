import { describe, expect, it } from "vitest";
import { displayLastName, playerLastName } from "./playerLastName";

describe("playerLastName", () => {
  it("drops generation suffixes and keeps hyphenated last names", () => {
    expect(playerLastName("Jabari Smith Jr.")).toBe("Smith");
    expect(playerLastName("Kenneth Walker III")).toBe("Walker");
    expect(playerLastName("Shai Gilgeous-Alexander")).toBe("Gilgeous-Alexander");
  });
});

describe("displayLastName", () => {
  it("prefers the full name when the stored last name is only a suffix", () => {
    expect(displayLastName("Jr.", "Darius Acuff Jr.")).toBe("Acuff");
    expect(displayLastName("Tatis Jr.")).toBe("Tatis");
  });
});
