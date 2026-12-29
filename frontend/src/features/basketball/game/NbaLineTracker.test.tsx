import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { NbaLineTracker } from "./NbaLineTracker";

const fetchNbaGameLines = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchNbaGameLines: (...args: unknown[]) => fetchNbaGameLines(...args),
  };
});

function renderTracker(detail = liveDetail()) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <NbaLineTracker detail={detail} />
    </QueryClientProvider>,
  );
}

function liveDetail() {
  return buildGameDetailFixture({
    league: "nba",
    status: "live",
    kickoff: "2026-12-25T01:00:00Z",
    away: {
      id: "away1",
      abbrev: "GSW",
      name: "Golden State Warriors",
      score: 80,
      record: null,
      last10: null,
      color: "#1D428A",
      logoUrl: null,
    },
    home: {
      id: "home1",
      abbrev: "MIL",
      name: "Milwaukee Bucks",
      score: 86,
      record: null,
      last10: null,
      color: "#00471B",
      logoUrl: null,
    },
    latestPlay: {
      id: "p1",
      clock: "6:00",
      period: 3,
      text: "Jump ball",
      teamId: null,
    },
  });
}

function book(sportsbook: string) {
  return {
    sportsbook,
    open: {
      away: {
        moneyline: 150,
        spread: { line: 2.5, price: -110 },
        total: { side: "over" as const, line: 226.5, price: -110 },
      },
      home: {
        moneyline: -170,
        spread: { line: -2.5, price: -110 },
        total: { side: "under" as const, line: 226.5, price: -110 },
      },
    },
    latest: {
      away: {
        moneyline: 136,
        spread: { line: 3.5, price: -110 },
        total: { side: "over" as const, line: 228.5, price: -110 },
      },
      home: {
        moneyline: -162,
        spread: { line: -3.5, price: -110 },
        total: { side: "under" as const, line: 228.5, price: -110 },
      },
    },
    latest_at: "2026-12-25T02:00:00Z",
  };
}

describe("NbaLineTracker", () => {
  it("shows live covering status against the closing spread", async () => {
    fetchNbaGameLines.mockResolvedValue({ books: [book("draftkings")] });
    renderTracker();
    expect(await screen.findByText("MIL covering by 2.5")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Closing lines" })).toBeInTheDocument();
    expect(screen.getByText("DraftKings")).toBeInTheDocument();
    expect(screen.getByText("Spread")).toBeInTheDocument();
    expect(screen.getByText("Total")).toBeInTheDocument();
    expect(screen.getByText("Money")).toBeInTheDocument();
    expect(screen.getByText("MIL -3.5")).toBeInTheDocument();
    expect(screen.getByText("MIL covering by 2.5")).toBeInTheDocument();
    expect(screen.getByText("MIL ahead by 6")).toBeInTheDocument();
    expect(screen.getByText("GSW +136 to win")).toBeInTheDocument();
  });

  it("shows the Pinnacle wordmark on the closing-lines board", async () => {
    fetchNbaGameLines.mockResolvedValue({ books: [book("pinnacle")] });
    renderTracker();
    expect(await screen.findByRole("img", { name: "Pinnacle Sports" })).toBeInTheDocument();
    expect(screen.queryByText("Closing lines · Pinnacle")).not.toBeInTheDocument();
  });

  it("uses final copy when the game is over", async () => {
    fetchNbaGameLines.mockResolvedValue({ books: [book("draftkings")] });
    renderTracker({ ...liveDetail(), status: "final" });
    expect(await screen.findByText("MIL covered by 2.5")).toBeInTheDocument();
    expect(screen.getByText("MIL won by 6")).toBeInTheDocument();
  });

  it("keeps the card when closing lines are missing", async () => {
    fetchNbaGameLines.mockResolvedValue({ books: [] });
    renderTracker();
    expect(await screen.findByTestId("nba-line-tracker")).toBeInTheDocument();
    expect(await screen.findByText("Closing lines unavailable")).toBeInTheDocument();
  });

  it("opens and closes the compare table", async () => {
    const user = userEvent.setup();
    fetchNbaGameLines.mockResolvedValue({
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
