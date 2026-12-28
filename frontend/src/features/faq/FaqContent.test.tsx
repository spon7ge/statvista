import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { FaqContent } from "./FaqContent";

const css = readFileSync(
  resolve(dirname(fileURLToPath(import.meta.url)), "../../app/ui.css"),
  "utf8",
);

describe("FaqContent", () => {
  it("answers product questions from the About copy", () => {
    render(<FaqContent />);

    expect(
      screen.getByRole("heading", { name: /what is statvista/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/sports research platform/i),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /which sports does statvista cover/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/MLB, NBA, WNBA, and NFL/)).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /which sportsbooks/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /ProphetX, Novig, Pinnacle, DraftKings, FanDuel, Kalshi, Polymarket, Bovada, Hard Rock Bet, Fanatics, BetMGM, BetRivers, theScore Bet, Fliff, bet365, PrizePicks, and Underdog/,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /odds board/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/compare player prop lines across sportsbooks/i),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /L5, L10, L15, and H2H/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /matchup pages/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /contact/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/coming soon/i)).toBeInTheDocument();
    expect(screen.queryByText(/not gambling advice/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Alex Gonzalez/)).not.toBeInTheDocument();
  });

  it("paints questions gold so they stand apart from the answers", () => {
    const questionRule = css.match(/\.faq-content h2\s*\{([^}]+)\}/);
    expect(questionRule?.[1]).toMatch(/color:\s*var\(--c4\)/);
    expect(css).toMatch(/\.faq-content\s*\{[^}]*color:\s*var\(--c3\)/);
  });
});
