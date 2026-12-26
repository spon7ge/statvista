import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const config = readFileSync(
  path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../vite.config.ts"),
  "utf8",
);

describe("Vite API proxy", () => {
  it("waits long enough for a 2,000-run nba_v1 simulation", () => {
    // The API waits up to 420s for the engine, plus 20s for a free slot.
    expect(config).toContain("timeout: 450_000");
    expect(config).toContain("proxyTimeout: 450_000");
  });
});
