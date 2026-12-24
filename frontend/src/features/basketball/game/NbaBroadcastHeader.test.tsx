import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { NbaBroadcastHeader } from "./NbaBroadcastHeader";

const detail = buildGameDetailFixture({
  league: "nba",
  status: "live",
  away: {
    id: "atl",
    abbrev: "ATL",
    name: "Atlanta Hawks",
    score: 101,
    record: null,
    last10: null,
    color: "#E03A3E",
    logoUrl: "https://example.com/atl.png",
  },
  home: {
    id: "den",
    abbrev: "DEN",
    name: "Denver Nuggets",
    score: 95,
    record: null,
    last10: null,
    color: "#0E2240",
    logoUrl: "https://example.com/den.png",
  },
});

const pacersAtClippers = buildGameDetailFixture({
  league: "nba",
  status: "live",
  away: {
    id: "11",
    abbrev: "IND",
    name: "Indiana Pacers",
    score: 122,
    record: "11-16",
    last10: null,
    color: "#002D62",
    logoUrl: "https://example.com/ind.png",
  },
  home: {
    id: "12",
    abbrev: "LAC",
    name: "LA Clippers",
    score: 114,
    record: "5-21",
    last10: null,
    color: "#C8102E",
    logoUrl: "https://example.com/lac.png",
  },
});

describe("NbaBroadcastHeader", () => {
  it("pins the away logo to the left edge and the home logo to the right edge", () => {
    render(<NbaBroadcastHeader detail={detail} />);

    const awayLogo = screen.getByTestId("nba-logo-away");
    const homeLogo = screen.getByTestId("nba-logo-home");
    expect(awayLogo).toHaveClass("left-0");
    expect(awayLogo).not.toHaveClass("right-0");
    expect(homeLogo).toHaveClass("right-0");
    expect(homeLogo).not.toHaveClass("left-0");
    expect(screen.getByTestId("nba-score-slab-away")).toHaveClass("items-end");
    expect(screen.getByTestId("nba-score-slab-home")).toHaveClass("items-start");
    expect(awayLogo).toHaveClass("h-[90px]");
    expect(homeLogo).toHaveClass("h-[90px]");
  });

  it("paints slabs with the raw team colors used in the stats below", () => {
    const spursAtBulls = buildGameDetailFixture({
      away: {
        id: "sas",
        abbrev: "SAS",
        name: "San Antonio Spurs",
        score: 108,
        record: null,
        last10: null,
        color: "#C4CED4",
        logoUrl: null,
      },
      home: {
        id: "chi",
        abbrev: "CHI",
        name: "Chicago Bulls",
        score: 101,
        record: null,
        last10: null,
        color: "#CE1141",
        logoUrl: null,
      },
    });
    render(<NbaBroadcastHeader detail={spursAtBulls} />);

    const away = screen.getByTestId("nba-score-slab-away");
    const home = screen.getByTestId("nba-score-slab-home");
    expect(away).toHaveStyle({ backgroundColor: "rgb(196, 206, 212)" });
    expect(home).toHaveStyle({ backgroundColor: "rgb(206, 17, 65)" });
    expect(away.querySelector("[class*='bg-black']")).toBeNull();
    expect(home.querySelector("[class*='bg-black']")).toBeNull();
    expect(within(away).getByText("SAS")).toHaveClass("text-c1");
    expect(within(away).getByText("108")).toHaveClass("text-c1");
    expect(within(home).getByText("CHI")).toHaveClass("text-c3");
    expect(within(home).getByText("101")).toHaveClass("text-c3");
  });

  it("shows record and abbrev above a slightly smaller score on each side", () => {
    render(<NbaBroadcastHeader detail={pacersAtClippers} />);

    const away = screen.getByTestId("nba-score-slab-away");
    const home = screen.getByTestId("nba-score-slab-home");
    expect(within(away).getByTestId("nba-score-meta-away")).toHaveTextContent(
      "11-16 IND",
    );
    expect(within(home).getByTestId("nba-score-meta-home")).toHaveTextContent(
      "LAC 5-21",
    );
    expect(within(away).queryByText("11-16 - IND")).not.toBeInTheDocument();
    expect(within(home).queryByText("LAC - 5-21")).not.toBeInTheDocument();
    expect(within(away).getByText("IND")).toHaveClass("text-[16px]");
    expect(within(home).getByText("LAC")).toHaveClass("text-[16px]");
    expect(within(away).getByText("122")).toHaveClass("text-[28px]");
    expect(within(home).getByText("114")).toHaveClass("text-[28px]");
    expect(within(away).getByText("122")).not.toHaveClass("text-5xl");
    expect(within(home).getByText("114")).not.toHaveClass("text-4xl");
    expect(screen.getByTestId("nba-logo-away")).toBeInTheDocument();
    expect(screen.getByTestId("nba-logo-home")).toBeInTheDocument();
  });
});
