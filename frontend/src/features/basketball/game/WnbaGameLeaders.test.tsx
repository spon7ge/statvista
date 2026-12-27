import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { buildScheduledDetail } from "../lib/testFixtures";
import type { GameDetailGameLeaders } from "../lib/types";
import { WnbaGameLeaders } from "./WnbaGameLeaders";

const scheduled = buildScheduledDetail({
  away: {
    id: "away1",
    abbrev: "LVA",
    name: "Las Vegas Aces",
    score: null,
    record: null,
    last10: null,
    color: "#000000",
    logoUrl: "https://example.com/lva.svg",
  },
  home: {
    id: "home1",
    abbrev: "NY",
    name: "New York Liberty",
    score: null,
    record: null,
    last10: null,
    color: "#86CEBC",
    logoUrl: "https://example.com/ny.svg",
  },
});

const gameLeadersPayload: GameDetailGameLeaders = {
  leaders: [
    {
      key: "ppg",
      label: "PPG",
      rank: 1,
      value: "26.6",
      playerId: "p1",
      lastName: "Wilson",
      teamAbbrev: "LVA",
      side: "away",
      headshotUrl:
        "https://a.espncdn.com/i/headshots/wnba/players/full/4066457.png",
    },
    {
      key: "rpg",
      label: "RPG",
      rank: 3,
      value: "9.4",
      playerId: "p2",
      lastName: "Stewart",
      teamAbbrev: "NY",
      side: "home",
      headshotUrl:
        "https://a.espncdn.com/i/headshots/wnba/players/full/3147657.png",
    },
    {
      key: "apg",
      label: "APG",
      rank: null,
      value: "8.1",
      playerId: "p3",
      lastName: "Gray",
      teamAbbrev: "LVA",
      side: "away",
      headshotUrl: null,
    },
  ],
};

describe("WnbaGameLeaders", () => {
  it("renders nothing when gameLeaders is null", () => {
    const { container } = render(
      <WnbaGameLeaders detail={{ ...scheduled, gameLeaders: null }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("renders nothing when leaders array is empty", () => {
    const { container } = render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: { leaders: [] } }}
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("renders title Game Leaders and three PPG/RPG/APG cards", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Game Leaders" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("wnba-game-leader-card-ppg")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-game-leader-card-rpg")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-game-leader-card-apg")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-game-leader-card-ppg")).toHaveStyle({
      backgroundColor: scheduled.away.color,
    });
    expect(screen.getByTestId("wnba-game-leader-card-ppg")).toHaveClass(
      "rounded-[16px]",
      "border",
      "border-line",
    );
    expect(screen.getByTestId("wnba-game-leader-card-rpg")).toHaveStyle({
      backgroundColor: scheduled.home.color,
    });
  });

  it("shows value, rank, last name, and headshot on each card", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    const ppgCard = screen.getByTestId("wnba-game-leader-card-ppg");
    expect(ppgCard).toHaveTextContent("PPG");
    expect(ppgCard).toHaveTextContent("26.6");
    expect(screen.getByTestId("wnba-game-leader-rank-ppg")).toHaveTextContent(
      "#1",
    );
    expect(ppgCard).toHaveTextContent("Wilson");
    expect(screen.getByTestId("wnba-game-leader-team-ppg")).toHaveTextContent(
      "LVA",
    );
    expect(
      ppgCard.querySelector('img[src="https://example.com/lva.svg"]'),
    ).toBeNull();
    expect(screen.getByTestId("wnba-game-leader-headshot-ppg")).toHaveAttribute(
      "src",
      gameLeadersPayload.leaders[0].headshotUrl,
    );

    const rpgCard = screen.getByTestId("wnba-game-leader-card-rpg");
    expect(rpgCard).toHaveTextContent("RPG");
    expect(rpgCard).toHaveTextContent("9.4");
    expect(screen.getByTestId("wnba-game-leader-rank-rpg")).toHaveTextContent(
      "#3",
    );
    expect(rpgCard).toHaveTextContent("Stewart");
    expect(screen.getByTestId("wnba-game-leader-team-rpg")).toHaveTextContent(
      "NY",
    );
    expect(screen.getByTestId("wnba-game-leader-team-apg")).toHaveTextContent(
      "LVA",
    );
  });

  it("places the team abbreviation under the last name", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    const card = screen.getByTestId("wnba-game-leader-card-ppg");
    const lastName = screen.getByText("Wilson");
    const team = screen.getByTestId("wnba-game-leader-team-ppg");
    const headshot = screen.getByTestId("wnba-game-leader-headshot-ppg");

    expect(card).toContainElement(lastName);
    expect(card).toContainElement(team);
    expect(
      lastName.compareDocumentPosition(team) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      team.compareDocumentPosition(headshot) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("omits rank when rank is null", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    expect(
      screen.queryByTestId("wnba-game-leader-rank-apg"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByTestId("wnba-game-leader-card-apg"),
    ).not.toHaveTextContent("#");
  });

  it("uses initials fallback when headshot is null", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    expect(
      screen.getByTestId("wnba-game-leader-headshot-fallback-apg"),
    ).toHaveTextContent("G");
    expect(
      screen.queryByTestId("wnba-game-leader-headshot-apg"),
    ).not.toBeInTheDocument();
  });

  it("falls back to initials when headshot image fails to load", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    fireEvent.error(screen.getByTestId("wnba-game-leader-headshot-ppg"));

    expect(
      screen.getByTestId("wnba-game-leader-headshot-fallback-ppg"),
    ).toHaveTextContent("W");
    expect(
      screen.queryByTestId("wnba-game-leader-headshot-ppg"),
    ).not.toBeInTheDocument();
  });

  it("keeps a long last name on one line", () => {
    render(
      <WnbaGameLeaders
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

    const card = screen.getByTestId("wnba-game-leader-card-ppg");
    const name = within(card).getByText("Gilgeous-Alexander");
    expect(card).toHaveClass("min-w-0");
    expect(name).toHaveClass("truncate", "w-full", "min-w-0", "max-w-full");
    expect(name).toHaveAttribute("title", "Gilgeous-Alexander");
  });

  it("shows the profile headshot without a circular crop", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    const headshot = screen.getByTestId("wnba-game-leader-headshot-ppg");
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(
      <WnbaGameLeaders
        detail={{ ...scheduled, gameLeaders: gameLeadersPayload }}
      />,
    );

    const card = screen.getByTestId("wnba-game-leader-card-ppg");
    const photo = screen.getByTestId("wnba-game-leader-photo-ppg");
    const headshot = screen.getByTestId("wnba-game-leader-headshot-ppg");

    expect(card).toHaveClass("grid-rows-2");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });
});
