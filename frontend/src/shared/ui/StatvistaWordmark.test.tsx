import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatvistaWordmark } from "./StatvistaWordmark";

const faviconSvg = readFileSync(
  resolve(dirname(fileURLToPath(import.meta.url)), "../../../public/favicon.svg"),
  "utf8",
);

const KIT_FAVICON_POINTS =
  "83.50,387.25 181.00,237.25 241.00,304.75 346.00,147.25 428.50,387.25";
const OLD_PEAK_POINTS = "5,23 12,11 16.5,17 23,6 28,21";

describe("StatvistaWordmark", () => {
  it("labels the lockup statvista with the horizontal peak logo", () => {
    render(<StatvistaWordmark />);
    const logo = screen.getByRole("img", { name: "statvista" });
    expect(logo).toHaveClass("wordmark-mark");
    expect(logo.tagName).toBe("IMG");
    expect(logo).toHaveAttribute(
      "src",
      expect.stringContaining("statvista-logo-horizontal"),
    );
    expect(screen.queryByText("statvista")).toBeNull();
    expect(logo.querySelector("polyline")).toBeNull();
  });

  it("uses the kit peak mark in the tab favicon", () => {
    expect(faviconSvg).toContain(`points="${KIT_FAVICON_POINTS}"`);
    expect(faviconSvg).toContain('fill="#12100c"');
    expect(faviconSvg).toContain('stroke="#f3ebda"');
    expect(faviconSvg).toContain('fill="#f0b429"');
    expect(faviconSvg).not.toContain(`points="${OLD_PEAK_POINTS}"`);
  });
});
