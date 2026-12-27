import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { NbaOddsBookBoardView } from "@/features/basketball/lib/nbaOddsBoard";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflGameOddsBoard } from "./NflGameOddsBoard";

const detail = buildNflGameDetailFixture({
  status: "scheduled",
  away: {
    id: "34",
    abbrev: "HOU",
    name: "Houston Texans",
    score: null,
    color: "#021018",
    alternateColor: null,
    logoUrl: null,
    record: "5-9",
    last5: "2-3",
  },
  home: {
    id: "21",
    abbrev: "PHI",
    name: "Philadelphia Eagles",
    score: null,
    color: "#06424d",
    alternateColor: null,
    logoUrl: null,
    record: "4-10",
    last5: "2-3",
  },
});

function makeBoard(sportsbook: string): NbaOddsBookBoardView {
  return {
    sportsbook,
    asOf: "2026-08-10T18:00:00Z",
    rows: [
      {
        side: "away",
        money: { kind: "money", price: 165 },
        total: { kind: "total", side: "over", line: 47.5, price: -110 },
        spread: { kind: "spread", line: 3.5, price: -108 },
      },
      {
        side: "home",
        money: { kind: "money", price: -195 },
        total: { kind: "total", side: "under", line: 47.5, price: -110 },
        spread: { kind: "spread", line: -3.5, price: -112 },
      },
    ],
  };
}

describe("NflGameOddsBoard", () => {
  it("shows Odds as of the asOf time in the header without a sportsbook label", () => {
    render(
      <NflGameOddsBoard detail={detail} boards={[makeBoard("pinnacle")]} />,
    );

    const header = screen.getByRole("heading", { name: "Odds" }).parentElement;
    expect(header?.textContent).toMatch(/Odds as of \d{1,2}:\d{2}\s[AP]M/);
    expect(header?.textContent).not.toMatch(/Lines as of/);
    expect(header?.textContent).not.toMatch(/Pinnacle/);
    expect(screen.getByTestId("nfl-odds-book-pinnacle")).toBeInTheDocument();
  });

  it("opens on Spread and switches markets from the tablist", async () => {
    const user = userEvent.setup();
    render(
      <NflGameOddsBoard
        detail={detail}
        boards={[makeBoard("draftkings"), makeBoard("fanduel")]}
      />,
    );

    expect(screen.getByRole("tab", { name: "Spread" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tablist", { name: "Odds market" })).toHaveClass(
      "rounded-[16px]",
      "border",
      "border-line",
    );
    expect(screen.getAllByText("+3.5").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("tab", { name: "Total" }));
    expect(screen.getByText("Over")).toBeInTheDocument();
    expect(screen.getAllByText("47.5").length).toBeGreaterThan(0);
  });

  it("shows an opening number when the saved line moved", () => {
    render(
      <NflGameOddsBoard
        detail={detail}
        boards={[makeBoard("draftkings")]}
        lines={[
          {
            sportsbook: "draftkings",
            open: {
              away: {
                moneyline: 165,
                spread: { line: 2.5, price: -110 },
                total: { side: "over", line: 47.5, price: -110 },
              },
              home: {
                moneyline: -195,
                spread: { line: -2.5, price: -110 },
                total: { side: "under", line: 47.5, price: -110 },
              },
            },
            latest: null,
            latest_at: null,
          },
        ]}
      />,
    );

    expect(screen.getByText("from +2.5")).toBeInTheDocument();
    expect(screen.getByText("from -2.5")).toBeInTheDocument();
  });

  it("still renders current prices when the lines call fails", () => {
    render(
      <NflGameOddsBoard
        detail={detail}
        boards={[makeBoard("draftkings")]}
        lines={null}
      />,
    );
    expect(screen.getByTestId("nfl-game-odds-board")).toBeInTheDocument();
    expect(screen.getAllByText("+3.5").length).toBeGreaterThan(0);
    expect(screen.queryByText(/^from /)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Show more odds" }),
    ).not.toBeInTheDocument();
  });
});
