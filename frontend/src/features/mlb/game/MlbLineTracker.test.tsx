import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { mlbLiveDetail } from "../lib/testFixtures";
import { MlbLineTracker } from "./MlbLineTracker";

const fetchMlbGameLines = vi.fn();

vi.mock("@/shared/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/lib/api")>();
  return {
    ...actual,
    fetchMlbGameLines: (...args: unknown[]) => fetchMlbGameLines(...args),
  };
});

function renderTracker(detail = liveDetail()) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MlbLineTracker detail={detail} />
    </QueryClientProvider>,
  );
}

function liveDetail() {
  return {
    ...mlbLiveDetail,
    startTime: "2026-10-02T00:00:00Z",
    away: { ...mlbLiveDetail.away, abbrev: "PHI", name: "Philadelphia Phillies", score: 2 },
    home: { ...mlbLiveDetail.home, abbrev: "ATL", name: "Atlanta Braves", score: 6 },
  };
}

function book(sportsbook: string) {
  return {
    sportsbook,
    open: {
      away: {
        moneyline: 150,
        spread: { line: 1.5, price: -110 },
        total: { side: "over" as const, line: 7.5, price: -110 },
      },
      home: {
        moneyline: -170,
        spread: { line: -1.5, price: -110 },
        total: { side: "under" as const, line: 7.5, price: -110 },
      },
    },
    latest: {
      away: {
        moneyline: 136,
        spread: { line: 1.5, price: -108 },
        total: { side: "over" as const, line: 7.5, price: -105 },
      },
      home: {
        moneyline: -162,
        spread: { line: -1.5, price: -112 },
        total: { side: "under" as const, line: 7.5, price: -115 },
      },
    },
    latest_at: "2026-10-02T02:00:00Z",
  };
}

describe("MlbLineTracker", () => {
  it("shows live covering status against the closing run line", async () => {
    fetchMlbGameLines.mockResolvedValue({ books: [book("draftkings")] });
    renderTracker();
    expect(await screen.findByText("ATL covering by 2.5")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Closing lines" })).toBeInTheDocument();
    expect(screen.getByText("DraftKings")).toBeInTheDocument();
    expect(screen.getByText("Spread")).toBeInTheDocument();
    expect(screen.getByText("Total")).toBeInTheDocument();
    expect(screen.getByText("Money")).toBeInTheDocument();
    expect(screen.getByText("ATL -1.5")).toBeInTheDocument();
    expect(screen.getByText("ATL covering by 2.5")).toBeInTheDocument();
    expect(screen.getByText("ATL ahead by 4")).toBeInTheDocument();
    expect(screen.getByText("PHI +136 to win")).toBeInTheDocument();
  });

  it("uses final copy when the game is over", async () => {
    fetchMlbGameLines.mockResolvedValue({ books: [book("draftkings")] });
    renderTracker({ ...liveDetail(), status: "final" });
    expect(await screen.findByText("ATL covered by 2.5")).toBeInTheDocument();
    expect(screen.getByText("ATL won by 4")).toBeInTheDocument();
  });

  it("keeps the card when closing lines are missing", async () => {
    fetchMlbGameLines.mockResolvedValue({ books: [] });
    renderTracker();
    expect(await screen.findByTestId("mlb-line-tracker")).toBeInTheDocument();
    expect(await screen.findByText("Closing lines unavailable")).toBeInTheDocument();
  });

  it("opens and closes the compare table", async () => {
    const user = userEvent.setup();
    fetchMlbGameLines.mockResolvedValue({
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
