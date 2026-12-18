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
});
