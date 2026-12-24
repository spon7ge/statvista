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

  it("labels Money Total Spread and shows a bold bookmaker at the top left of each pair", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("caesars")]}
      />,
    );

    expect(screen.getByText("Money")).toBeInTheDocument();
    expect(screen.getByText("Total")).toBeInTheDocument();
    expect(screen.getByText("Spread")).toBeInTheDocument();
    expect(screen.queryByText("Bookmaker")).not.toBeInTheDocument();
    const book = screen.getByTestId("mlb-odds-book-caesars");
    expect(book).toHaveTextContent("Caesars");
    expect(book).toHaveClass("font-bold", "justify-start");
    expect(book.querySelector("svg")).toHaveAttribute("aria-label", "Caesars");
    expect(book.querySelector("svg path")).toHaveAttribute("fill", "#C5A459");
    expect(
      book.compareDocumentPosition(screen.getByText("WSH")) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(screen.getByText("+113")).toBeInTheDocument();
    expect(screen.getByText("-115")).toBeInTheDocument();
  });

  it("shows the FanDuel mark beside the bold top-left FanDuel label", () => {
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
    expect(
      book.compareDocumentPosition(screen.getByText("WSH")) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("stacks multiple books with a bold book label above each pair", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("prophetx"), makeBoard("novig")]}
      />,
    );

    expect(screen.getByTestId("mlb-odds-book-prophetx")).toHaveTextContent(
      "ProphetX",
    );
    expect(screen.getByTestId("mlb-odds-book-novig")).toHaveTextContent(
      "Novig",
    );
  });

  it("renders money, total, and spread tiles from the board", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[makeBoard("pinnacle")]}
      />,
    );

    expect(screen.getByText("+113")).toBeInTheDocument();
    expect(screen.getByText("o7.5")).toBeInTheDocument();
    expect(screen.getByText("u7.5")).toBeInTheDocument();
    expect(screen.getByText("+1.5")).toBeInTheDocument();
    expect(screen.getByText("-1.5")).toBeInTheDocument();
    expect(screen.getByText("-113")).toBeInTheDocument();
    expect(screen.getByText("-182")).toBeInTheDocument();
    expect(screen.getByText("WSH")).toBeInTheDocument();
    expect(screen.getByText("PHI")).toBeInTheDocument();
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

  it("shows the line and dashes only the price when the price is missing", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[
          makeBoard("pinnacle", {
            rows: [
              {
                side: "away",
                money: { kind: "money", price: null },
                total: { kind: "total", side: "over", line: 8.5, price: null },
                spread: { kind: "spread", line: -1.5, price: null },
              },
              {
                side: "home",
                money: { kind: "money", price: null },
                total: { kind: "total", side: "under", line: 8.5, price: null },
                spread: { kind: "spread", line: 1.5, price: null },
              },
            ],
          }),
        ]}
      />,
    );

    expect(screen.getByText("o8.5")).toBeInTheDocument();
    expect(screen.getByText("u8.5")).toBeInTheDocument();
    expect(screen.getByText("-1.5")).toBeInTheDocument();
    expect(screen.getByText("+1.5")).toBeInTheDocument();
    // 2 money primary dashes + 4 total/spread secondary price dashes
    expect(screen.getAllByText("–")).toHaveLength(6);
    expect(screen.getByTestId("mlb-odds-book-pinnacle")).toHaveTextContent(
      "Pinnacle",
    );
  });

  it("renders a dash for missing odds", () => {
    render(
      <MlbGameOddsBoard
        detail={mlbScheduledDetail}
        boards={[
          makeBoard("pinnacle", {
            sportsbook: "pinnacle",
            rows: [
              {
                side: "away",
                money: { kind: "money", price: null },
                total: { kind: "total", side: "over", line: null, price: null },
                spread: { kind: "spread", line: null, price: null },
              },
              {
                side: "home",
                money: { kind: "money", price: null },
                total: { kind: "total", side: "under", line: null, price: null },
                spread: { kind: "spread", line: null, price: null },
              },
            ],
          }),
        ]}
      />,
    );

    // 2 money primary + 4 total/spread primary + 4 total/spread secondary
    expect(screen.getAllByText("–")).toHaveLength(10);
  });

  it("shows the first three books and reveals the rest from a dropdown", async () => {
    const user = userEvent.setup();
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
    expect(
      screen.queryByTestId("mlb-odds-book-draftkings"),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Show more odds" }));
    expect(screen.getByTestId("mlb-odds-book-draftkings")).toBeInTheDocument();
  });
});
