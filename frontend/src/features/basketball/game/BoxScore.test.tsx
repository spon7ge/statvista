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
              "REB",
              "OREB",
              "DREB",
              "AST",
              "STL",
              "BLK",
              "+/-",
              "TOV",
              "PF",
              "FG",
              "3P",
              "FT",
              "TS%",
            ],
            away: [
              {
                name: "Kayla Thornton",
                didNotPlay: false,
                values: [
                  "25",
                  "6",
                  "8",
                  "4",
                  "4",
                  "2",
                  "0",
                  "0",
                  "+6",
                  "0",
                  "5",
                  "2-7",
                  "2-5",
                  "0-0",
                  "42.9",
                ],
              },
              {
                name: "Gabby Williams",
                didNotPlay: true,
                values: Array(15).fill(""),
              },
            ],
            home: [
              {
                name: "Alyssa Thomas",
                didNotPlay: false,
                values: [
                  "30",
                  "12",
                  "7",
                  "2",
                  "5",
                  "5",
                  "1",
                  "0",
                  "+4",
                  "2",
                  "3",
                  "5-10",
                  "0-1",
                  "2-2",
                  "55.1",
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
    expect(screen.getAllByText("TOV").length).toBeGreaterThan(0);
    expect(screen.getAllByText("3P").length).toBeGreaterThan(0);
    expect(screen.getAllByText("TS%").length).toBeGreaterThan(0);
    const headers = screen.getAllByText("MIN")[0]?.parentElement;
    expect(headers).toHaveTextContent(
      "PlayerMINPTSREBOREBDREBASTSTLBLK+/-TOVPFFG3PFTTS%",
    );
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
          away: {
            ...buildGameDetailFixture().away,
            logoUrl: "https://example.com/gs.png",
          },
          home: {
            ...buildGameDetailFixture().home,
            logoUrl: "https://example.com/phx.png",
          },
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
    expect(away.querySelector("table")).not.toBeNull();
    expect(within(away).getByText("Starters")).toBeInTheDocument();
    expect(within(away).getByText("Jalen Brunson")).toBeInTheDocument();
    expect(within(away).getByText("28")).toHaveClass("whitespace-nowrap");
    expect(within(away).getByText("110")).toBeInTheDocument();
    expect(within(away).getByText("Golden State Valkyries")).toBeInTheDocument();
    expect(within(away).queryByText("GS")).not.toBeInTheDocument();
    expect(within(away).getByRole("img", { name: "Golden State Valkyries" })).toHaveAttribute(
      "src",
      "https://example.com/gs.png",
    );
    const dnp = within(away).getByTestId("nba-box-dnp-away");
    expect(dnp).not.toHaveAttribute("open");
    expect(dnp).toHaveTextContent("Miles McBride (Coach's Decision)");

    const group = screen.getByRole("group", { name: "Box score team" });
    expect(group).toHaveClass("rounded-full", "bg-c2", "p-1");
    const awayPill = screen.getByRole("button", { name: "Warriors" });
    const homePill = screen.getByRole("button", { name: "Suns" });
    expect(awayPill).toHaveAttribute("aria-pressed", "true");
    expect(awayPill).toHaveClass("rounded-full", "bg-[var(--white)]", "text-c1");
    expect(homePill).toHaveClass("rounded-full", "text-c3");
    expect(awayPill).toHaveTextContent("Warriors");
    expect(homePill).toHaveTextContent("Suns");
    expect(within(awayPill).queryByRole("img")).not.toBeInTheDocument();
    expect(within(homePill).queryByRole("img")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "GS" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "PHX" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "AWY" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "HOM" })).not.toBeInTheDocument();

    expect(screen.getByTestId("nba-box-team-home")).toHaveClass("hidden");
    expect(screen.getByTestId("nba-box-team-home")).not.toHaveClass("xl:block");
    await user.click(homePill);
    expect(screen.getByTestId("nba-box-team-away")).toHaveClass("hidden");
    expect(screen.getByTestId("nba-box-team-home")).not.toHaveClass("hidden");
    expect(homePill).toHaveAttribute("aria-pressed", "true");
  });

  it("does not print a closing-line line under NBA box rows", () => {
    render(
      <BoxScore
        detail={buildGameDetailFixture({
          league: "nba",
          status: "final",
          boxScore: {
            columns: ["MIN", "PTS", "REB", "OREB", "DREB", "AST", "STL", "BLK", "+/-", "TOV", "PF", "FG", "3P", "FT", "TS%"],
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
      />,
    );
    expect(screen.queryByTestId("nba-box-close")).not.toBeInTheDocument();
    expect(screen.queryByText(/PTS 31 \//)).not.toBeInTheDocument();
    expect(screen.getByText("Jayson Tatum")).toBeInTheDocument();
    expect(screen.getByText("31")).toBeInTheDocument();
  });
});
