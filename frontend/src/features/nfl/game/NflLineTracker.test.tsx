import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflLineTracker } from "./NflLineTracker";

const fetchNflGameLines = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNflGameLines: (...args: unknown[]) => fetchNflGameLines(...args),
  };
});

function renderTracker(detail = liveDetail()) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <NflLineTracker detail={detail} />
    </QueryClientProvider>,
  );
}

function liveDetail() {
  const base = buildNflGameDetailFixture();
  return buildNflGameDetailFixture({
    status: "live",
    kickoff: "2026-12-25T01:00:00Z",
    away: { ...base.away, abbrev: "HOU", name: "Houston Texans", score: 10 },
    home: { ...base.home, abbrev: "PHI", name: "Philadelphia Eagles", score: 16 },
  });
}

function book(sportsbook: string) {
  return {
    sportsbook,
    open: {
      away: {
        moneyline: 150,
        spread: { line: 2.5, price: -110 },
        total: { side: "over" as const, line: 41.5, price: -110 },
      },
      home: {
        moneyline: -170,
        spread: { line: -2.5, price: -110 },
        total: { side: "under" as const, line: 41.5, price: -110 },
      },
    },
    latest: {
      away: {
        moneyline: 136,
        spread: { line: 3.5, price: -108 },
        total: { side: "over" as const, line: 42.5, price: -105 },
      },
      home: {
        moneyline: -162,
        spread: { line: -3.5, price: -112 },
        total: { side: "under" as const, line: 42.5, price: -115 },
      },
    },
    latest_at: "2026-12-25T02:00:00Z",
  };
}

describe("NflLineTracker", () => {
  it("shows live covering status against the closing spread", async () => {
    fetchNflGameLines.mockResolvedValue({ books: [book("draftkings")] });
    renderTracker();
    expect(await screen.findByText("PHI covering by 2.5")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Closing lines" })).toBeInTheDocument();
    expect(screen.getByText("DraftKings")).toBeInTheDocument();
    expect(screen.getByText("Spread")).toBeInTheDocument();
    expect(screen.getByText("Total")).toBeInTheDocument();
    expect(screen.getByText("Money")).toBeInTheDocument();
    expect(screen.getByText("PHI -3.5")).toBeInTheDocument();
    expect(screen.getByText("PHI covering by 2.5")).toBeInTheDocument();
    expect(screen.getByText("PHI ahead by 6")).toBeInTheDocument();
    expect(screen.getByText("HOU +136 to win")).toBeInTheDocument();
  });

  it("uses final copy when the game is over", async () => {
    fetchNflGameLines.mockResolvedValue({ books: [book("draftkings")] });
    renderTracker({ ...liveDetail(), status: "final" });
    expect(await screen.findByText("PHI covered by 2.5")).toBeInTheDocument();
    expect(screen.getByText("PHI won by 6")).toBeInTheDocument();
  });

  it("keeps the card when closing lines are missing", async () => {
    fetchNflGameLines.mockResolvedValue({ books: [] });
    renderTracker();
    expect(await screen.findByTestId("nfl-line-tracker")).toBeInTheDocument();
    expect(await screen.findByText("Closing lines unavailable")).toBeInTheDocument();
  });

  it("opens and closes the compare table", async () => {
    const user = userEvent.setup();
    fetchNflGameLines.mockResolvedValue({
      books: [book("draftkings"), book("fanduel")],
    });
    renderTracker();
    const toggle = await screen.findByRole("button", { name: "Compare 2 books" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("tab", { name: "Spread" })).toBeInTheDocument();
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("tab", { name: "Spread" })).not.toBeInTheDocument();
  });
});
