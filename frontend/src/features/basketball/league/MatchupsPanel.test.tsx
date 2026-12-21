import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { MatchupsDateNav, MatchupsPanel } from "./MatchupsPanel";
import type { MatchupGame } from "./types";

const live: MatchupGame = {
  id: "live-1",
  espnEventId: "1",
  league: "wnba",
  status: "live",
  statusLabel: "Q4 3:31",
  away: { abbrev: "GS", name: "Golden State Valkyries", score: 77 },
  home: { abbrev: "PHX", name: "Phoenix Mercury", score: 78 },
};

const finalGame: MatchupGame = {
  id: "final-1",
  espnEventId: "2",
  league: "wnba",
  status: "final",
  statusLabel: "Final",
  away: { abbrev: "ATL", name: "Atlanta Dream", score: 82 },
  home: { abbrev: "DAL", name: "Dallas Wings", score: 81 },
};

const scheduled: MatchupGame = {
  id: "sched-1",
  espnEventId: "3",
  league: "nba",
  status: "scheduled",
  statusLabel: "8:00 PM ET",
  away: { abbrev: "BOS", name: "Boston Celtics", score: null },
  home: { abbrev: "NYK", name: "New York Knicks", score: null },
};

const postponed: MatchupGame = {
  id: "ppd-1",
  espnEventId: "4",
  league: "nba",
  status: "scheduled",
  statusLabel: "Postponed",
  away: { abbrev: "MIA", name: "Miami Heat", score: null },
  home: { abbrev: "ORL", name: "Orlando Magic", score: null },
};

const laterLive: MatchupGame = {
  id: "live-2",
  espnEventId: "5",
  league: "nba",
  status: "halftime",
  statusLabel: "Halftime",
  away: { abbrev: "LAL", name: "Los Angeles Lakers", score: 50 },
  home: { abbrev: "GSW", name: "Golden State Warriors", score: 48 },
};

const laterFinal: MatchupGame = {
  id: "final-2",
  espnEventId: "6",
  league: "nba",
  status: "final",
  statusLabel: "Final",
  away: { abbrev: "DEN", name: "Denver Nuggets", score: 110 },
  home: { abbrev: "MIN", name: "Minnesota Timberwolves", score: 101 },
};

function cardNames() {
  return screen
    .getAllByText(
      /Golden State Valkyries|Atlanta Dream|Boston Celtics|Miami Heat|Los Angeles Lakers|Denver Nuggets/,
    )
    .map((node) => node.textContent);
}

function renderPanel(games: MatchupGame[], props = {}) {
  return render(
    <MemoryRouter>
      <MatchupsPanel games={games} {...props} />
    </MemoryRouter>,
  );
}

function renderDateNav(props = {}) {
  return render(
    <MatchupsDateNav
      selectedDate="2026-08-01"
      todayDate="2026-08-01"
      onPrevDay={() => {}}
      onNextDay={() => {}}
      onGoToday={() => {}}
      {...props}
    />,
  );
}

describe("MatchupsPanel", () => {
  it("splits live and rest of the slate", () => {
    renderPanel([live, finalGame]);
    expect(
      screen.queryByText(/open a card for box score/i),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "Games" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Live now")).toBeInTheDocument();
    expect(screen.getByText("Rest of the slate")).toBeInTheDocument();
    expect(screen.getByText("Live now").nextElementSibling).toHaveClass(
      "grid",
      "md:grid-cols-2",
    );
    expect(screen.getByText("Rest of the slate").nextElementSibling).toHaveClass(
      "grid",
      "md:grid-cols-2",
    );
  });

  it("enables day navigation and returns to today from center control", async () => {
    const user = userEvent.setup();
    const onPrevDay = vi.fn();
    const onNextDay = vi.fn();
    const onGoToday = vi.fn();
    renderDateNav({
      selectedDate: "2026-07-28",
      todayDate: "2026-08-01",
      onPrevDay,
      onNextDay,
      onGoToday,
    });
    expect(screen.getByRole("button", { name: /previous day/i })).toBeEnabled();
    expect(screen.getByRole("button", { name: /next day/i })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Jul 28" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /previous day/i }));
    await user.click(screen.getByRole("button", { name: /next day/i }));
    await user.click(screen.getByRole("button", { name: "Jul 28" }));
    expect(onPrevDay).toHaveBeenCalledOnce();
    expect(onNextDay).toHaveBeenCalledOnce();
    expect(onGoToday).toHaveBeenCalledOnce();
  });

  it("shows Today label on the slate date", () => {
    renderDateNav();
    expect(screen.getByRole("button", { name: "Today" })).toBeInTheDocument();
  });

  it("shows empty slate copy when no games", () => {
    renderPanel([]);
    expect(screen.getByText("No games on this slate")).toBeInTheDocument();
  });

  it("hides Live now when no in-progress games", () => {
    renderPanel([finalGame]);
    expect(screen.queryByText("Live now")).not.toBeInTheDocument();
    expect(screen.getByText("Rest of the slate")).toBeInTheDocument();
  });

  it("announces an error when games cannot load", () => {
    renderPanel([], { isError: true });
    expect(screen.getByRole("status")).toHaveTextContent(
      "Unable to load games",
    );
  });

  it("orders status-order cards live, upcoming, then finished with no headings", () => {
    renderPanel(
      [finalGame, scheduled, live, postponed, laterFinal, laterLive],
      { layout: "status-order" },
    );
    expect(screen.queryByText("Live now")).not.toBeInTheDocument();
    expect(screen.queryByText("Rest of the slate")).not.toBeInTheDocument();
    expect(cardNames()).toEqual([
      "Golden State Valkyries",
      "Los Angeles Lakers",
      "Boston Celtics",
      "Miami Heat",
      "Atlanta Dream",
      "Denver Nuggets",
    ]);
  });

  it("keeps Live now and Rest of the slate when layout is omitted", () => {
    renderPanel([live, finalGame]);
    expect(screen.getByText("Live now")).toBeInTheDocument();
    expect(screen.getByText("Rest of the slate")).toBeInTheDocument();
  });
});
