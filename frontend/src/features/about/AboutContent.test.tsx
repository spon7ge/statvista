import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { AboutContent } from "./AboutContent";

describe("AboutContent", () => {
  it("renders the stats-on banner and site story without a personal name", () => {
    render(<AboutContent />);

    expect(
      screen.getByRole("heading", { name: /^stats on\.$/i }),
    ).toBeInTheDocument();

    expect(
      screen.getByText(/sports research platform/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText(/player props/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/MLB/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/NBA/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/WNBA/).length).toBeGreaterThan(0);
    expect(screen.getByText(/NFL/)).toBeInTheDocument();
    expect(screen.queryByText(/tennis/i)).not.toBeInTheDocument();
    expect(screen.getByText(/hit rates/i)).toBeInTheDocument();
    expect(
      screen.getByText(/compare player prop lines across sportsbooks/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/dedicated matchup pages/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/research site for sports stats/i),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText(/The board puts the line/i),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/Saint Mary.s College of California/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/jumping between different sports websites/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/simpler way to look up games/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/personal solution to a problem I experienced/i),
    ).toBeInTheDocument();
    expect(screen.queryByText(/not gambling advice/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/I built statvista as a data science/i)).not.toBeInTheDocument();

    expect(screen.queryByText(/Alex Gonzalez/)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /tech stack/i }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText(/Frontend: React, Tailwind/)).not.toBeInTheDocument();
  });
});
