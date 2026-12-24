import { describe, expect, it } from "vitest";
import { playerSlug } from "./playerSlug";

it("slugs Ja'Marr Chase", () => {
  expect(playerSlug("Ja'Marr Chase")).toBe("jamarr-chase");
});
