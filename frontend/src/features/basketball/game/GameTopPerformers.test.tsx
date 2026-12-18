import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { TopPerformers } from "./GameTopPerformers";

const live = buildGameDetailFixture({
  league: "nba",
  status: "live",
  boxScore: {
    columns: ["MIN", "PTS", "REB", "AST"],
    away: [
      {
        name: "Stephen Curry",
        didNotPlay: false,
        values: ["32", "18", "4", "6"],
        espnAthleteId: "3975",
      },
    ],
    home: [
      {
        name: "Kevin Durant",
        didNotPlay: false,
        values: ["36", "31", "7", "4"],
        espnAthleteId: null,
      },
    ],
  },
});

describe("TopPerformers", () => {
  it("renders nothing without leaders", () => {
    const { container } = render(
      <TopPerformers detail={{ ...live, boxScore: null }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("renders Top Performers with PTS, AST, and REB cards", () => {
    render(<TopPerformers detail={live} />);

    expect(screen.getByTestId("nba-top-performers")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Top Performers" }),
    ).toBeInTheDocument();

    const points = screen.getByTestId("nba-top-performer-card-pts");
    expect(points).toHaveTextContent("PTS");
    expect(points).toHaveTextContent("31");
    expect(points).toHaveTextContent("Durant");
    expect(points).toHaveStyle({ backgroundColor: live.home.color });
    expect(screen.getByTestId("nba-top-performer-headshot-fallback-pts")).toHaveTextContent(
      "D",
    );

    const assists = screen.getByTestId("nba-top-performer-card-ast");
    expect(assists).toHaveTextContent("AST");
    expect(assists).toHaveTextContent("6");
    expect(assists).toHaveTextContent("Curry");
    expect(assists).toHaveStyle({ backgroundColor: live.away.color });
    expect(screen.getByTestId("nba-top-performer-headshot-ast")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nba/players/full/3975.png",
    );

    expect(screen.getByTestId("nba-top-performer-card-reb")).toHaveTextContent("REB");
    expect(screen.getByTestId("nba-top-performer-card-reb")).toHaveTextContent("7");
  });

  it("falls back to initials when the headshot fails to load", () => {
    render(<TopPerformers detail={live} />);

    fireEvent.error(screen.getByTestId("nba-top-performer-headshot-ast"));

    expect(
      screen.getByTestId("nba-top-performer-headshot-fallback-ast"),
    ).toHaveTextContent("C");
  });

  it("uses the league in test ids", () => {
    render(<TopPerformers detail={{ ...live, league: "wnba" }} />);
    expect(screen.getByTestId("wnba-top-performers")).toBeInTheDocument();
  });
});
