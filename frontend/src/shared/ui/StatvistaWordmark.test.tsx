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

const PEAK_POINTS = "5,23 12,11 16.5,17 23,6 28,21";

describe("StatvistaWordmark", () => {
  it("labels the lockup statvista with the peak mark", () => {
    render(<StatvistaWordmark />);
    const mark = screen.getByRole("img", { name: "statvista" });
    expect(screen.getByText("statvista")).toHaveClass("wordmark-type");
    expect(screen.getByTestId("statvista-mark")).toHaveClass("wordmark-mark");
    expect(screen.getByTestId("statvista-mark")).toHaveAttribute(
      "viewBox",
      "2 2.5 28 23",
    );
    expect(mark.querySelector(`polyline[points="${PEAK_POINTS}"]`)).toBeTruthy();
    expect(mark.querySelector('polyline[stroke="var(--c3)"]')).toBeTruthy();
    expect(mark.querySelector('circle[fill="var(--c4)"]')).toBeTruthy();
    expect(mark.querySelector("path")).toBeNull();
    expect(mark).not.toHaveClass("w-[186px]");
  });

  it("uses the same peak geometry in the tab favicon", () => {
    expect(faviconSvg).toContain(`points="${PEAK_POINTS}"`);
    expect(faviconSvg).toContain('stroke="#f3ebda"');
    expect(faviconSvg).toContain('cx="23" cy="6" r="2.5"');
    expect(faviconSvg).toContain('fill="#f0b429"');
    expect(faviconSvg).not.toContain("M3 16C8 7 24 7 29 16");
  });
});
