import { describe, expect, it } from "vitest";
import { playerSlug } from "./playerSlug";

const SLUG_CASES: [string, string][] = [
  ["Shai Gilgeous-Alexander", "shai-gilgeous-alexander"],
  ["Luka Dončić", "luka-doncic"],
  ["De'Aaron Fox", "deaaron-fox"],
  ["P.J. Washington", "pj-washington"],
  ["Jaren Jackson Jr.", "jaren-jackson-jr"],
];

describe("playerSlug", () => {
  it.each(SLUG_CASES)("slugs %s as %s", (name, slug) => {
    expect(playerSlug(name)).toBe(slug);
  });
});
