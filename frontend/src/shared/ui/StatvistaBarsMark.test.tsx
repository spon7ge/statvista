import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatvistaBarsMark } from "./StatvistaBarsMark";

describe("StatvistaBarsMark", () => {
  it("draws the peak mark in currentColor", () => {
    render(<StatvistaBarsMark />);
    const mark = screen.getByTestId("statvista-bars-mark");
    expect(mark.querySelector("polyline")).toBeTruthy();
    expect(mark.querySelector("circle")).toBeTruthy();
    expect(mark.querySelector("rect")).toBeNull();
    expect(mark).toHaveAttribute("stroke", "currentColor");
  });
});
