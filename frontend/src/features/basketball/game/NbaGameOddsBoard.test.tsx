import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { buildScheduledDetail } from "../lib/testFixtures";
import type { NbaOddsBookBoardView } from "../lib/nbaOddsBoard";
import { NbaGameOddsBoard } from "./NbaGameOddsBoard";

const detail = buildScheduledDetail();

function makeBoard(sportsbook: string): NbaOddsBookBoardView {
  return {
    sportsbook,
    asOf: "2026-08-10T18:00:00Z",
    rows: [
      {
        side: "away",
        money: { kind: "money", price: 165 },
        total: { kind: "total", side: "over", line: 220.5, price: -110 },
        spread: { kind: "spread", line: 4.5, price: -108 },
      },
      {
        side: "home",
        money: { kind: "money", price: -195 },
        total: { kind: "total", side: "under", line: 220.5, price: -110 },
        spread: { kind: "spread", line: -4.5, price: -112 },
      },
    ],
  };
}

describe("NbaGameOddsBoard", () => {
  it("shows Odds as of the asOf time in the header without a sportsbook label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("pinnacle")]} />,
    );

    const header = screen.getByRole("heading", { name: "Odds" }).parentElement;
    expect(header?.textContent).toMatch(/Odds as of \d{1,2}:\d{2}\s[AP]M/);
    expect(header?.textContent).not.toMatch(/Lines as of/);
    expect(header?.textContent).not.toMatch(/Pinnacle/);
    expect(screen.getByTestId("nba-odds-book-pinnacle")).toBeInTheDocument();
  });

  it("shows a bold bookmaker at the top left of each pair", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("caesars")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-caesars");
    expect(book).toHaveTextContent("Caesars");
    expect(book).toHaveClass("font-bold", "justify-start");
    expect(book.querySelector("svg")).toHaveAttribute("aria-label", "Caesars");
    expect(book.querySelector("svg path")).toHaveAttribute("fill", "#C5A459");
    expect(screen.getAllByText("MIN").length).toBeGreaterThan(0);
  });

  it("shows the Hard Rock, Fanatics, BetRivers, and theScore marks beside the book labels", () => {
    const { rerender } = render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("hardrock")]} />,
    );
    const hardrock = screen.getByTestId("nba-odds-book-hardrock");
    expect(hardrock).toHaveTextContent("Hard Rock Bet");
    expect(hardrock.querySelector("svg")).toHaveAttribute(
      "aria-label",
      "HARDROCK",
    );
    expect(hardrock.querySelector("svg path")).toHaveAttribute(
      "fill",
      "#6A46F3",
    );

    rerender(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("fanatics")]} />,
    );
    const fanatics = screen.getByTestId("nba-odds-book-fanatics");
    expect(fanatics).toHaveTextContent("Fanatics");
    expect(fanatics.querySelector("svg")).toHaveAttribute(
      "aria-label",
      "FANATICS",
    );
    expect(fanatics.querySelector("svg path")).toHaveAttribute(
      "fill",
      "#D14A39",
    );

    rerender(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("betrivers")]} />,
    );
    const betrivers = screen.getByTestId("nba-odds-book-betrivers");
    expect(betrivers).toHaveTextContent("BetRivers");
    expect(betrivers.querySelector("svg")).toHaveAttribute(
      "aria-label",
      "BETRIVERS",
    );
    expect(betrivers.querySelector("svg path")).toHaveAttribute(
      "fill",
      "#FDB61B",
    );

    rerender(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("thescore")]} />,
    );
    const thescore = screen.getByTestId("nba-odds-book-thescore");
    expect(thescore).toHaveTextContent("theScore Bet");
    expect(thescore.querySelector("svg")).toHaveAttribute(
      "aria-label",
      "THESCOREBET",
    );
    expect(thescore.querySelector("svg path")).toHaveAttribute(
      "fill",
      "#016EFF",
    );

    rerender(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("betmgm")]} />,
    );
    const betmgm = screen.getByTestId("nba-odds-book-betmgm");
    expect(betmgm.querySelector("svg path")).toHaveAttribute("fill", "#C0A971");

    rerender(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("fliff")]} />,
    );
    const fliff = screen.getByTestId("nba-odds-book-fliff");
    expect(fliff.querySelector("svg path")).toHaveAttribute("fill", "#42E359");
  });

  it("shows the Bovada mark beside the bold top-left Bovada label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("bovada")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-bovada");
    expect(book).toHaveTextContent("Bovada");
    expect(book.querySelector("svg")).toHaveAttribute("viewBox", "0 0 56 56");
    expect(book.querySelector("svg")).toHaveAttribute("aria-label", "Bovada");
    const path = book.querySelector("svg path");
    expect(path).toHaveAttribute("fill", "#CE2029");
    expect(path?.getAttribute("d") ?? "").toMatch(/^M37\.0968/);
  });

  it("shows the Pinnacle mark beside the bold top-left Pinnacle label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("pinnacle")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-pinnacle");
    expect(book).toHaveTextContent("Pinnacle");
    const path = book.querySelector("svg path");
    expect(path).toHaveAttribute("fill", "#E84C00");
    expect(path?.getAttribute("d") ?? "").toMatch(/^M23\.6274/);
  });

  it("shows the DraftKings mark beside the bold top-left DraftKings label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("draftkings")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-draftkings");
    expect(book).toHaveTextContent("DraftKings");
    expect(book.querySelector("svg")).toHaveAttribute("viewBox", "0 0 14 15");
    const path = book.querySelector("svg path");
    expect(path).toHaveAttribute("fill", "#75B338");
    expect(path?.getAttribute("d") ?? "").toMatch(/^M6\.1211/);
  });

  it("shows the PrizePicks mark beside the bold top-left PrizePicks label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("prizepicks")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-prizepicks");
    expect(book).toHaveTextContent("PrizePicks");
    const svg = book.querySelector("svg");
    expect(svg).toHaveAttribute("width", "20");
    expect(svg).toHaveAttribute("height", "20");
    expect(svg).toHaveAttribute("viewBox", "0 0 12 12");
    expect(svg?.querySelector("title")).toHaveTextContent("PrizePicks");
    const path = svg?.querySelector("path");
    expect(path).toHaveAttribute("fill", "#7514F5");
    expect(path?.getAttribute("d") ?? "").toMatch(/^M11\.0377/);
  });

  it("shows the Kalshi mark beside the bold top-left Kalshi label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("kalshi")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-kalshi");
    expect(book).toHaveTextContent("Kalshi");
    const svg = book.querySelector("svg");
    expect(svg).toHaveAttribute("width", "20");
    expect(svg).toHaveAttribute("height", "20");
    expect(svg).toHaveAttribute("viewBox", "0 0 56 56");
    expect(svg).toHaveAttribute("aria-label", "KALSHI");
    const path = svg?.querySelector("path");
    expect(path).toHaveAttribute("fill", "#5FCF9A");
    expect(path?.getAttribute("d") ?? "").toMatch(/^M12\.1777/);
  });

  it("shows the Polymarket mark beside the bold top-left Polymarket label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("polymarket")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-polymarket");
    expect(book).toHaveTextContent("Polymarket");
    const svg = book.querySelector("svg");
    expect(svg).toHaveAttribute("width", "20");
    expect(svg).toHaveAttribute("height", "20");
    expect(svg).toHaveAttribute("viewBox", "0 0 56 56");
    expect(svg).toHaveAttribute("aria-label", "POLYMARKET");
    const path = svg?.querySelector("path");
    expect(path).toHaveAttribute("fill", "#1493FF");
    expect(path?.getAttribute("d") ?? "").toMatch(/^M44\.4352/);
  });

  it("shows the ProphetX mark beside the bold top-left ProphetX label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("prophetx")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-prophetx");
    expect(book).toHaveTextContent("ProphetX");
    const svg = book.querySelector("svg");
    expect(svg).toHaveAttribute("width", "20");
    expect(svg).toHaveAttribute("height", "20");
    expect(svg).toHaveAttribute("viewBox", "0 0 19 12");
    expect(svg?.querySelector("path")?.getAttribute("d") ?? "").toMatch(/^M16\.0022/);
  });

  it("shows the Novig mark beside the bold top-left Novig label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("novig")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-novig");
    expect(book).toHaveTextContent("Novig");
    const svg = book.querySelector("svg");
    expect(svg).toHaveAttribute("width", "20");
    expect(svg).toHaveAttribute("height", "20");
    expect(svg).toHaveAttribute("viewBox", "0 0 56 56");
    expect(svg?.querySelectorAll("path")).toHaveLength(2);
  });

  it("shows the FanDuel mark beside the bold top-left FanDuel label", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("fanduel")]} />,
    );

    const book = screen.getByTestId("nba-odds-book-fanduel");
    expect(book).toHaveTextContent("FanDuel");
    expect(book).toHaveClass("font-bold", "justify-start");
    expect(book.querySelector("svg")).toHaveAttribute("viewBox", "0 0 14 12");
    const path = book.querySelector("svg path");
    expect(path).toHaveAttribute("fill", "#1493FF");
    expect(path?.getAttribute("d") ?? "").toMatch(/^M6\.73209/);
  });

  it("shows every book that has the selected market", () => {
    render(
      <NbaGameOddsBoard
        detail={detail}
        boards={[
          makeBoard("pinnacle"),
          makeBoard("prophetx"),
          makeBoard("novig"),
          makeBoard("kalshi"),
          makeBoard("polymarket"),
        ]}
      />,
    );

    expect(screen.getByTestId("nba-odds-book-pinnacle")).toBeInTheDocument();
    expect(screen.getByTestId("nba-odds-book-prophetx")).toBeInTheDocument();
    expect(screen.getByTestId("nba-odds-book-novig")).toBeInTheDocument();
    expect(screen.getByTestId("nba-odds-book-kalshi")).toBeInTheDocument();
    expect(screen.getByTestId("nba-odds-book-polymarket")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Show more odds" }),
    ).not.toBeInTheDocument();
  });

  it("fills only the best line with the original yellow and the outer-board border", () => {
    const draftkings = makeBoard("draftkings");
    const fanduel = makeBoard("fanduel");
    fanduel.rows[0]!.spread = { kind: "spread", line: 4.5, price: -105 };

    render(
      <NbaGameOddsBoard detail={detail} boards={[draftkings, fanduel]} />,
    );

    const bestAway = screen.getByTestId("nba-odds-book-fanduel").parentElement
      ?.children[1];
    const otherAway = screen.getByTestId("nba-odds-book-draftkings")
      .parentElement?.children[1];

    expect(bestAway).toHaveTextContent("+4.5");
    expect(bestAway).toHaveClass(
      "rounded-[16px]",
      "border",
      "border-line",
      "bg-c4",
      "text-c1",
    );
    expect(otherAway).toHaveTextContent("+4.5");
    expect(otherAway).not.toHaveClass("rounded-[16px]");
    expect(otherAway).not.toHaveClass("border");
    expect(otherAway).not.toHaveClass("bg-c4");
  });

  it("opens on Spread and switches markets from the tablist", async () => {
    const user = userEvent.setup();
    render(
      <NbaGameOddsBoard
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
    expect(screen.getAllByText("+4.5").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("tab", { name: "Total" }));
    expect(screen.getByRole("tab", { name: "Total" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByText("Over")).toBeInTheDocument();
    expect(screen.getByText("Under")).toBeInTheDocument();
    expect(screen.getAllByText("220.5").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("tab", { name: "Money" }));
    expect(screen.getAllByText("+165").length).toBeGreaterThan(0);
    expect(screen.getAllByText("-195").length).toBeGreaterThan(0);
  });

  it("shows an opening number when the saved line moved", () => {
    render(
      <NbaGameOddsBoard
        detail={detail}
        boards={[makeBoard("draftkings")]}
        lines={[
          {
            sportsbook: "draftkings",
            open: {
              away: {
                moneyline: 165,
                spread: { line: 2.5, price: -110 },
                total: { side: "over", line: 220.5, price: -110 },
              },
              home: {
                moneyline: -195,
                spread: { line: -2.5, price: -110 },
                total: { side: "under", line: 220.5, price: -110 },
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

  it("hides openers when the lines call has no opener", () => {
    render(
      <NbaGameOddsBoard detail={detail} boards={[makeBoard("draftkings")]} />,
    );
    expect(screen.queryByText(/^from /)).not.toBeInTheDocument();
  });

  it("still renders current prices when the lines call fails", () => {
    render(
      <NbaGameOddsBoard
        detail={detail}
        boards={[makeBoard("draftkings")]}
        lines={null}
      />,
    );
    expect(screen.getByTestId("nba-game-odds-board")).toBeInTheDocument();
    expect(screen.getAllByText("+4.5").length).toBeGreaterThan(0);
    expect(screen.queryByText(/^from /)).not.toBeInTheDocument();
  });
});
