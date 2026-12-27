import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { buildScheduledDetail } from "../lib/testFixtures";
import type { GameDetailGameLeaders } from "../lib/types";
import { NbaGameLeaders } from "./NbaGameLeaders";

const scheduled = buildScheduledDetail({
  league: "nba",
  away: {
    id: "away1",
    abbrev: "HOU",
    name: "Houston Rockets",
    score: null,
    record: null,
    last10: null,
    color: "#CE1141",
    logoUrl: "https://example.com/hou.svg",
  },
  home: {
    id: "home1",
    abbrev: "MEM",
    name: "Memphis Grizzlies",
    score: null,
    record: null,
    last10: null,
    color: "#5D76A9",
    logoUrl: "https://example.com/mem.svg",
  },
});

const gameLeadersPayload: GameDetailGameLeaders = {
  leaders: [
    {
      key: "ppg",
      label: "PPG",
      rank: 1,
      value: "28.4",
      playerId: "p1",
      lastName: "Durant",
      teamAbbrev: "HOU",
      side: "away",
      headshotUrl:
        "https://a.espncdn.com/i/headshots/nba/players/full/3202.png",
    },
    {
      key: "rpg",
      label: "RPG",
      rank: 3,
      value: "11.2",
      playerId: "p2",
      lastName: "Jackson",
      teamAbbrev: "MEM",
      side: "home",
      headshotUrl:
        "https://a.espncdn.com/i/headshots/nba/players/full/4279888.png",
    },
    {
      key: "apg",
      label: "APG",
      rank: null,
      value: "8.1",
      playerId: "p3",
      lastName: "VanVleet",
      teamAbbrev: "HOU",
      side: "away",
      headshotUrl: null,
    },
  ],
};

describe("NbaGameLeaders", () => {
  it("renders nothing when gameLeaders is null", () => {
    const { container } = render(
      <NbaGameLeaders detail={{ ...scheduled, gameLeaders: null }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("shows last name and team abbreviation on each card", () => {
    render(
      <NbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    expect(screen.getByTestId("nba-game-leader-card-ppg")).toHaveTextContent(
      "Durant",
    );
    expect(screen.getByTestId("nba-game-leader-card-ppg")).toHaveClass(
      "rounded-[16px]",
      "border",
      "border-line",
    );
    expect(screen.getByTestId("nba-game-leader-team-ppg")).toHaveTextContent(
      "HOU",
    );
    expect(screen.getByTestId("nba-game-leader-team-rpg")).toHaveTextContent(
      "MEM",
    );
    expect(screen.getByTestId("nba-game-leader-team-apg")).toHaveTextContent(
      "HOU",
    );
  });

  it("places the team abbreviation under the last name", () => {
    render(
      <NbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    const card = screen.getByTestId("nba-game-leader-card-ppg");
    const lastName = screen.getByText("Durant");
    const team = screen.getByTestId("nba-game-leader-team-ppg");
    const headshot = screen.getByTestId("nba-game-leader-headshot-ppg");

    expect(card).toContainElement(lastName);
    expect(card).toContainElement(team);
    expect(
      lastName.compareDocumentPosition(team) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      team.compareDocumentPosition(headshot) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("shows the last name when the leader has a generation suffix", () => {
    render(
      <NbaGameLeaders
        detail={{
          ...scheduled,
          gameLeaders: {
            leaders: [
              {
                ...gameLeadersPayload.leaders[0]!,
                name: "Jabari Smith Jr.",
                lastName: "Jr.",
              },
            ],
          },
        }}
      />,
    );

    expect(screen.getByText("Smith")).toBeInTheDocument();
    expect(screen.queryByText("Jr.")).not.toBeInTheDocument();
  });

  it("keeps a long last name on one line", () => {
    render(
      <NbaGameLeaders
        detail={{
          ...scheduled,
          gameLeaders: {
            leaders: [
              {
                ...gameLeadersPayload.leaders[0]!,
                lastName: "Gilgeous-Alexander",
              },
            ],
          },
        }}
      />,
    );

    const card = screen.getByTestId("nba-game-leader-card-ppg");
    const name = within(card).getByText("Gilgeous-Alexander");
    expect(card).toHaveClass("min-w-0");
    expect(name).toHaveClass("truncate", "w-full", "min-w-0", "max-w-full");
    expect(name).toHaveAttribute("title", "Gilgeous-Alexander");
  });

  it("shows the profile headshot without a circular crop", () => {
    render(
      <NbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    const headshot = screen.getByTestId("nba-game-leader-headshot-ppg");
    expect(headshot).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nba/players/full/3202.png",
    );
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(
      <NbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    const card = screen.getByTestId("nba-game-leader-card-ppg");
    const photo = screen.getByTestId("nba-game-leader-photo-ppg");
    const headshot = screen.getByTestId("nba-game-leader-headshot-ppg");

    expect(card).toHaveClass("grid-rows-2");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });
});
