import { fireEvent, render, screen, within } from "@testing-library/react";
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

  it("renders Top Performers with Points, Rebounds, and Assists cards", () => {
    render(<TopPerformers detail={live} />);

    expect(screen.getByTestId("nba-top-performers")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Top Performers" }),
    ).toBeInTheDocument();

    const cards = screen.getByTestId("nba-top-performers").querySelectorAll(
      "[data-testid^='nba-top-performer-card-']",
    );
    expect([...cards].map((card) => card.getAttribute("data-testid"))).toEqual([
      "nba-top-performer-card-pts",
      "nba-top-performer-card-reb",
      "nba-top-performer-card-ast",
    ]);

    const points = screen.getByTestId("nba-top-performer-card-pts");
    expect(points).toHaveTextContent("Points");
    expect(points).toHaveTextContent("31");
    expect(points).toHaveTextContent("Durant");
    expect(points).toHaveTextContent(live.home.abbrev);
    expect(points).toHaveStyle({ backgroundColor: live.home.color });
    expect(points).toHaveClass("rounded-[16px]", "border", "border-line");
    expect(screen.getByTestId("nba-top-performer-headshot-fallback-pts")).toHaveTextContent(
      "D",
    );

    const rebounds = screen.getByTestId("nba-top-performer-card-reb");
    expect(rebounds).toHaveTextContent("Rebounds");
    expect(rebounds).toHaveTextContent("7");
    expect(rebounds).toHaveTextContent("Durant");
    expect(rebounds).toHaveTextContent(live.home.abbrev);

    const assists = screen.getByTestId("nba-top-performer-card-ast");
    expect(assists).toHaveTextContent("Assists");
    expect(assists).toHaveTextContent("6");
    expect(assists).toHaveTextContent("Curry");
    expect(assists).toHaveTextContent(live.away.abbrev);
    expect(assists).toHaveStyle({ backgroundColor: live.away.color });
    expect(screen.getByTestId("nba-top-performer-headshot-ast")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nba/players/full/3975.png",
    );
  });

  it("keeps a long last name on one line", () => {
    render(
      <TopPerformers
        detail={{
          ...live,
          boxScore: {
            ...live.boxScore!,
            home: [
              {
                name: "Shai Gilgeous-Alexander",
                didNotPlay: false,
                values: ["36", "34", "5", "4"],
                espnAthleteId: null,
              },
            ],
          },
        }}
      />,
    );

    const points = screen.getByTestId("nba-top-performer-card-pts");
    const name = within(points).getByText("Gilgeous-Alexander");
    expect(name).toHaveClass("truncate", "w-full", "min-w-0", "max-w-full");
    expect(name).toHaveAttribute("title", "Gilgeous-Alexander");
  });

  it("falls back to initials when the headshot fails to load", () => {
    render(<TopPerformers detail={live} />);

    fireEvent.error(screen.getByTestId("nba-top-performer-headshot-ast"));

    expect(
      screen.getByTestId("nba-top-performer-headshot-fallback-ast"),
    ).toHaveTextContent("C");
  });

  it("shows the last name when the performer has a generation suffix", () => {
    render(
      <TopPerformers
        detail={{
          ...live,
          boxScore: {
            ...live.boxScore!,
            away: [
              {
                name: "Scotty Pippen Jr.",
                didNotPlay: false,
                values: ["32", "40", "4", "6"],
                espnAthleteId: null,
              },
            ],
          },
        }}
      />,
    );

    expect(
      within(screen.getByTestId("nba-top-performer-card-pts")).getByText("Pippen"),
    ).toBeInTheDocument();
    expect(screen.queryByText("Jr.")).not.toBeInTheDocument();
  });

  it("uses the league in test ids", () => {
    render(<TopPerformers detail={{ ...live, league: "wnba" }} />);
    expect(screen.getByTestId("wnba-top-performers")).toBeInTheDocument();
  });

  it("shows the WNBA profile headshot without a circular crop", () => {
    render(<TopPerformers detail={{ ...live, league: "wnba" }} />);

    const headshot = screen.getByTestId("wnba-top-performer-headshot-ast");
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the WNBA headshot fill the bottom half of the card", () => {
    render(<TopPerformers detail={{ ...live, league: "wnba" }} />);

    const card = screen.getByTestId("wnba-top-performer-card-ast");
    const photo = screen.getByTestId("wnba-top-performer-photo-ast");
    const headshot = screen.getByTestId("wnba-top-performer-headshot-ast");

    expect(card).toHaveClass("grid-rows-2");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });

  it("shows the NBA profile headshot without a circular crop", () => {
    render(<TopPerformers detail={live} />);

    const headshot = screen.getByTestId("nba-top-performer-headshot-ast");
    expect(headshot).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nba/players/full/3975.png",
    );
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the NBA headshot fill the bottom half of the card", () => {
    render(<TopPerformers detail={live} />);

    const card = screen.getByTestId("nba-top-performer-card-ast");
    const photo = screen.getByTestId("nba-top-performer-photo-ast");
    const headshot = screen.getByTestId("nba-top-performer-headshot-ast");

    expect(card).toHaveClass("grid-rows-2");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });

  it("uses dark text on a San Antonio card and light text on a dark team card", () => {
    render(
      <TopPerformers
        detail={{
          ...live,
          away: {
            ...live.away,
            abbrev: "SAS",
            name: "San Antonio Spurs",
            color: "#C4CED4",
          },
          home: {
            ...live.home,
            abbrev: "CHI",
            name: "Chicago Bulls",
            color: "#CE1141",
          },
        }}
      />,
    );

    const spurs = screen.getByTestId("nba-top-performer-card-ast");
    expect(within(spurs).getByText("Assists")).toHaveClass("text-c1");
    expect(within(spurs).getByText("6")).toHaveClass("text-c1");
    expect(within(spurs).getByText("Curry")).toHaveClass("text-c1");
    expect(within(spurs).getByText("SAS")).toHaveClass("text-c1");

    const bulls = screen.getByTestId("nba-top-performer-card-pts");
    expect(within(bulls).getByText("Points")).toHaveClass("text-c3");
    expect(within(bulls).getByText("CHI")).toHaveClass("text-c3");
  });
});
