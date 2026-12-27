import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { MlbOddsBookBoardView } from "../lib/mlbOddsBoard";
import { MlbGameOddsBoard } from "./MlbGameOddsBoard";
import { mlbScheduledDetail } from "../lib/testFixtures";

function makeBoard(
  sportsbook: string,
  overrides: Partial<MlbOddsBookBoardView> = {},
): MlbOddsBookBoardView {
  return {
    sportsbook,
    asOf: "2026-08-05T18:00:00Z",
    rows: [
      {
        side: "away",
        money: { kind: "money", price: 113 },
        total: { kind: "total", side: "over", line: 7.5, price: -113 },
        spread: { kind: "spread", line: 1.5, price: -182 },
      },
      {
        side: "home",
        money: { kind: "money", price: -115 },
        total: { kind: "total", side: "under", line: 7.5, price: 108 },
        spread: { kind: "spread", line: -1.5, price: 174 },
      },
    ],
    ...overrides,
  };
}

describe("MlbGameOddsBoard", () => {
  it("renders unavailable when boards is empty", () => {
    render(<MlbGameOddsBoard detail={mlbScheduledDetail} boards={[]} />);

    expect(screen.getByTestId("mlb-game-odds-board")).toBeInTheDocument();
    expect(screen.getByText("Odds unavailable")).toBeInTheDocument();
  });

  it("renders loading while odds are pending", () => {
    render(
      <MlbGameOddsBoard detail={mlbScheduledDetail} boards={[]} isPending />,
    );

    expect(screen.getByText("Loading odds…")).toBeInTheDocument();
    expect(screen.queryByText("Odds unavailable")).not.toBeInTheDocument();
  });

  it("shows the Caesars mark beside the bold Caesars label", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("caesars")]}
      />,
    );

    const book = screen.getByTestId("mlb-odds-book-caesars");
    expect(book).toHaveTextContent("Caesars");
    expect(book).toHaveClass("font-bold", "justify-start");
    expect(book.querySelector("svg")).toHaveAttribute("aria-label", "Caesars");
    expect(book.querySelector("svg path")).toHaveAttribute("fill", "#C5A459");
  });

  it("shows the FanDuel mark beside the bold FanDuel label", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("fanduel")]}
      />,
    );

    const book = screen.getByTestId("mlb-odds-book-fanduel");
    expect(book).toHaveTextContent("FanDuel");
    expect(book).toHaveClass("font-bold", "justify-start");
    expect(book.querySelector("svg")).toHaveAttribute("viewBox", "0 0 14 12");
    expect(book.querySelector("svg path")).toHaveAttribute("fill", "#1493FF");
  });

  it("shows Odds as of the asOf time in the header without a sportsbook label", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("pinnacle")]}
      />,
    );

    const header = screen.getByRole("heading", { name: "Odds" }).parentElement;
    expect(header?.textContent).toMatch(/Odds as of \d{1,2}:\d{2}\s[AP]M/);
    expect(header?.textContent).not.toMatch(/Lines as of/);
    expect(header?.textContent).not.toMatch(/Pinnacle/);
    expect(screen.getByTestId("mlb-odds-book-pinnacle")).toBeInTheDocument();
  });

  it("opens on Spread and switches markets from the tablist", async () => {
    const user = userEvent.setup();
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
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
    expect(screen.getAllByText("+1.5").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("tab", { name: "Total" }));
    expect(screen.getByText("Over")).toBeInTheDocument();
    expect(screen.getAllByText("7.5").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("tab", { name: "Money" }));
    expect(screen.getAllByText("+113").length).toBeGreaterThan(0);
    expect(screen.getAllByText("-115").length).toBeGreaterThan(0);
  });

  it("shows every book that has the selected market", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[
          makeBoard("pinnacle"),
          makeBoard("prophetx"),
          makeBoard("novig"),
          makeBoard("draftkings"),
        ]}
      />,
    );

    expect(screen.getByTestId("mlb-odds-book-pinnacle")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-odds-book-prophetx")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-odds-book-novig")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-odds-book-draftkings")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Show more odds" }),
    ).not.toBeInTheDocument();
  });

  it("shows an opening number when the saved line moved", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("draftkings")]}
        lines={[
          {
            sportsbook: "draftkings",
            open: {
              away: {
                moneyline: 113,
                spread: { line: 2.5, price: -110 },
                total: { side: "over", line: 7.5, price: -110 },
              },
              home: {
                moneyline: -115,
                spread: { line: -2.5, price: -110 },
                total: { side: "under", line: 7.5, price: -110 },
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
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("draftkings")]}
        lines={null}
      />,
    );
    expect(screen.getByTestId("mlb-game-odds-board")).toBeInTheDocument();
    expect(screen.getAllByText("+1.5").length).toBeGreaterThan(0);
    expect(screen.queryByText(/^from /)).not.toBeInTheDocument();
  });
});
