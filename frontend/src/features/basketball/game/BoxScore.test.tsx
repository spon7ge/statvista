import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { BoxScore } from "./BoxScore";
import { buildGameDetailFixture } from "../lib/testFixtures";

describe("BoxScore", () => {
  it("renders both team box scores with player stats and DNP", () => {
    render(
      <BoxScore
        detail={buildGameDetailFixture({
          boxScore: {
            columns: [
              "MIN",
              "PTS",
              "FG",
              "3PT",
              "FT",
              "REB",
              "AST",
              "TO",
              "STL",
              "BLK",
              "OREB",
              "DREB",
              "PF",
              "+/-",
            ],
            away: [
              {
                name: "Kayla Thornton",
                didNotPlay: false,
                values: [
                  "25",
                  "6",
                  "2-7",
                  "2-5",
                  "0-0",
                  "8",
                  "2",
                  "0",
                  "0",
                  "0",
                  "4",
                  "4",
                  "5",
                  "+6",
                ],
              },
              {
                name: "Gabby Williams",
                didNotPlay: true,
                values: Array(14).fill(""),
              },
            ],
            home: [
              {
                name: "Alyssa Thomas",
                didNotPlay: false,
                values: [
                  "30",
                  "12",
                  "5-10",
                  "0-1",
                  "2-2",
                  "7",
                  "5",
                  "2",
                  "1",
                  "0",
                  "2",
                  "5",
                  "3",
                  "+4",
                ],
              },
            ],
          },
        })}
      />,
    );

    expect(screen.getByText("GS")).toBeInTheDocument();
    expect(screen.getByText("Golden State Valkyries")).toBeInTheDocument();
    expect(screen.getByText("PHX")).toBeInTheDocument();
    expect(screen.getByText("Kayla Thornton")).toBeInTheDocument();
    expect(screen.getByText("Gabby Williams")).toBeInTheDocument();
    expect(screen.getByText("DNP")).toBeInTheDocument();
    expect(screen.getByText("Alyssa Thomas")).toBeInTheDocument();
    expect(screen.getAllByText("MIN").length).toBeGreaterThan(0);
    expect(screen.getAllByText("+/-").length).toBeGreaterThan(0);
  });

  it("renders away and home in separate stacked GameSections", () => {
    render(
      <BoxScore
        detail={buildGameDetailFixture({
          boxScore: {
            columns: ["MIN", "PTS"],
            away: [
              { name: "Kayla Thornton", didNotPlay: false, values: ["25", "6"] },
            ],
            home: [
              { name: "Alyssa Thomas", didNotPlay: false, values: ["30", "12"] },
            ],
          },
        })}
      />,
    );

    const root = screen.getByTestId("wnba-box-score");
    expect(root).toHaveClass("space-y-4");

    const away = screen.getByTestId("wnba-box-team-away");
    const home = screen.getByTestId("wnba-box-team-home");
    expect(away.tagName.toLowerCase()).toBe("section");
    expect(home.tagName.toLowerCase()).toBe("section");
    expect(away).toHaveClass("game-section", "bg-c2", "!p-3");
    expect(home).toHaveClass("game-section", "bg-c2", "!p-3");
    expect(away).not.toBe(home);
    expect(
      away.compareDocumentPosition(home) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    expect(within(away).getByText("Kayla Thornton")).toBeInTheDocument();
    expect(within(home).getByText("Alyssa Thomas")).toBeInTheDocument();
  });

  it("omits empty team card and still wraps the other", () => {
    render(
      <BoxScore
        detail={buildGameDetailFixture({
          boxScore: {
            columns: ["MIN", "PTS"],
            away: [
              { name: "Kayla Thornton", didNotPlay: false, values: ["25", "6"] },
            ],
            home: [],
          },
        })}
      />,
    );
    expect(screen.getByTestId("wnba-box-team-away")).toBeInTheDocument();
    expect(screen.queryByTestId("wnba-box-team-home")).not.toBeInTheDocument();
  });

  it("renders nothing without box score data", () => {
    const { container } = render(
      <BoxScore detail={buildGameDetailFixture({ boxScore: null })} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("wraps content in the quiet GameSection surface", () => {
    render(
      <BoxScore
        detail={buildGameDetailFixture({
          boxScore: {
            columns: ["MIN", "PTS"],
            away: [
              {
                name: "Kayla Thornton",
                didNotPlay: false,
                values: ["25", "6"],
              },
            ],
            home: [],
          },
        })}
      />,
    );
    const section = screen.getByTestId("wnba-box-team-away");
    expect(section).toHaveClass("game-section", "bg-c2", "!p-3");
  });

  it("groups NBA starters, a collapsed DNP line, and totals", async () => {
    const user = userEvent.setup();
    render(
      <BoxScore
        detail={buildGameDetailFixture({
          league: "nba",
          boxScore: {
            columns: ["MIN", "PTS"],
            awayTotals: ["240", "110"],
            homeTotals: ["240", "108"],
            away: [
              {
                name: "Jalen Brunson",
                didNotPlay: false,
                starter: true,
                values: ["32", "28"],
              },
              {
                name: "Miles McBride",
                didNotPlay: true,
                starter: false,
                dnpReason: "Coach's Decision",
                values: ["", ""],
              },
            ],
            home: [
              {
                name: "Jayson Tatum",
                didNotPlay: false,
                starter: false,
                values: ["36", "31"],
              },
            ],
          },
        })}
      />,
    );

    const away = screen.getByTestId("nba-box-team-away");
    expect(within(away).getByText("Starters")).toBeInTheDocument();
    expect(within(away).getByText("Jalen Brunson")).toBeInTheDocument();
    expect(within(away).getByText("110")).toBeInTheDocument();
    const dnp = within(away).getByTestId("nba-box-dnp-away");
    expect(dnp).not.toHaveAttribute("open");
    expect(dnp).toHaveTextContent("Miles McBride (Coach's Decision)");

    expect(screen.getByTestId("nba-box-team-home")).toHaveClass("hidden");
    await user.click(screen.getByRole("button", { name: "HOM" }));
    expect(screen.getByTestId("nba-box-team-away")).toHaveClass("hidden");
    expect(screen.getByTestId("nba-box-team-home")).not.toHaveClass("hidden");
  });

  it("shows a final points close on the NBA box", () => {
    render(
      <BoxScore
        detail={buildGameDetailFixture({
          league: "nba",
          status: "final",
          boxScore: {
            columns: ["MIN", "PTS", "FG", "3PT", "FT", "REB", "AST", "TO", "STL", "BLK", "OREB", "DREB", "PF", "+/-"],
            away: [
              {
                name: "Jayson Tatum",
                didNotPlay: false,
                starter: true,
                values: ["36", "31", "10-20", "3-8", "8-8", "8", "5", "2", "1", "0", "1", "7", "2", "+4"],
              },
            ],
            home: [],
          },
        })}
        closes={[
          {
            book: "prizepicks",
            market_raw: "player_points",
            subject_name: "Jayson Tatum",
            side: "over",
            open: { line: 25.5 },
            closing: { line: 26.5 },
          },
        ]}
      />,
    );
    expect(screen.getByTestId("nba-box-close")).toHaveTextContent("PTS 31 / 26.5 ✓");
  });
});
