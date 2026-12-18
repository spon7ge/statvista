import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildScheduledDetail } from "../lib/testFixtures";
import { NbaPregameBroadcastHeader } from "./NbaPregameBroadcastHeader";

const detail = buildScheduledDetail({
  league: "nba",
  away: {
    id: "okc",
    abbrev: "OKC",
    name: "Oklahoma City Thunder",
    score: null,
    record: "15-16",
    last10: "4-6",
    color: "#007AC1",
    logoUrl: "https://example.com/okc.png",
  },
  home: {
    id: "cha",
    abbrev: "CHA",
    name: "Charlotte Hornets",
    score: null,
    record: "9-20",
    last10: "4-6",
    color: "#1D1160",
    logoUrl: "https://example.com/cha.png",
  },
});

describe("NbaPregameBroadcastHeader", () => {
  it("pins logos to the outer edges and stacks record, team name, and last 10 toward the middle", () => {
    render(<NbaPregameBroadcastHeader detail={detail} />);

    const awayLogo = screen.getByTestId("nba-pregame-logo-away");
    const homeLogo = screen.getByTestId("nba-pregame-logo-home");
    expect(awayLogo).toHaveClass("left-0");
    expect(awayLogo).not.toHaveClass("right-0");
    expect(homeLogo).toHaveClass("right-0");
    expect(homeLogo).not.toHaveClass("left-0");

    const away = screen.getByTestId("nba-pregame-slab-away");
    const home = screen.getByTestId("nba-pregame-slab-home");
    expect(within(away).getByText("Thunder")).toBeInTheDocument();
    expect(within(away).queryByText(/Oklahoma/)).not.toBeInTheDocument();
    expect(within(home).getByText("Hornets")).toBeInTheDocument();
    expect(within(home).queryByText(/Charlotte/)).not.toBeInTheDocument();

    const awayRecord = within(away).getByText("15-16");
    const awayName = within(away).getByText("Thunder");
    const awayLast = within(away).getByText("4-6 in Last 10");
    expect(
      awayRecord.compareDocumentPosition(awayName) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      awayName.compareDocumentPosition(awayLast) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    expect(away.querySelector("[data-testid=nba-pregame-meta-away]")).toHaveClass(
      "items-end",
    );
    expect(home.querySelector("[data-testid=nba-pregame-meta-home]")).toHaveClass(
      "items-start",
    );
  });

  it("paints slabs with the raw team colors used in the stats below", () => {
    const spursAtBulls = buildScheduledDetail({
      league: "nba",
      away: {
        id: "sas",
        abbrev: "SAS",
        name: "San Antonio Spurs",
        score: null,
        record: "12-10",
        last10: "6-4",
        color: "#C4CED4",
        logoUrl: null,
      },
      home: {
        id: "chi",
        abbrev: "CHI",
        name: "Chicago Bulls",
        score: null,
        record: "11-11",
        last10: "5-5",
        color: "#CE1141",
        logoUrl: null,
      },
    });
    render(<NbaPregameBroadcastHeader detail={spursAtBulls} />);

    const away = screen.getByTestId("nba-pregame-slab-away");
    const home = screen.getByTestId("nba-pregame-slab-home");
    expect(away).toHaveStyle({ backgroundColor: "rgb(196, 206, 212)" });
    expect(home).toHaveStyle({ backgroundColor: "rgb(206, 17, 65)" });
    expect(away.querySelector("[class*='bg-black']")).toBeNull();
    expect(home.querySelector("[class*='bg-black']")).toBeNull();
    expect(within(away).getByText("Spurs")).toHaveClass("text-c1");
    expect(within(home).getByText("Bulls")).toHaveClass("text-c3");
  });
});
