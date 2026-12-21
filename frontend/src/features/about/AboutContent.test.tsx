import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { AboutContent } from "./AboutContent";

describe("AboutContent", () => {
  it("renders the stats-on banner and site story without a personal name", () => {
    render(<AboutContent />);

    expect(
      screen.getByRole("heading", { name: /^stats on\.$/i }),
    ).toBeInTheDocument();

    expect(screen.getAllByText(/research site/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/player props/i)).toBeInTheDocument();
    expect(screen.getByText(/MLB/)).toBeInTheDocument();
    expect(screen.getByText(/NBA/)).toBeInTheDocument();
    expect(screen.getByText(/WNBA/)).toBeInTheDocument();
    expect(screen.getByText(/NFL/)).toBeInTheDocument();
    expect(screen.getByText(/tennis/i)).toBeInTheDocument();
    expect(screen.getByText(/hit rates/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Saint Mary.s College of California/),
    ).toBeInTheDocument();
    expect(screen.getByText(/not gambling advice/i)).toBeInTheDocument();

    expect(screen.queryByText(/Alex Gonzalez/)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /tech stack/i }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText(/Frontend: React, Tailwind/)).not.toBeInTheDocument();
  });
});
