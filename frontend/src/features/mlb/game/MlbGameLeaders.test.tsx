import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { MlbOpenPlayerProvider } from "@/features/mlb/player/openPlayer";
import { MlbGameLeaders } from "./MlbGameLeaders";
import { mlbScheduledDetail } from "../lib/testFixtures";
import type { MlbGameLeaders as MlbGameLeadersPayload } from "../lib/types";

const gameLeadersPayload: MlbGameLeadersPayload = {
  leaders: [
    {
      key: "hr",
      label: "HR",
      rank: 1,
      value: "42",
      playerId: "p1",
      lastName: "Schwarber",
      name: "Kyle Schwarber",
      teamAbbrev: "PHI",
      side: "home",
      headshotUrl:
        "https://a.espncdn.com/i/headshots/mlb/players/full/33192.png",
    },
    {
      key: "avg",
      label: "AVG",
      rank: 3,
      value: ".312",
      playerId: "p2",
      lastName: "Abrams",
      teamAbbrev: "WSH",
      side: "away",
      headshotUrl:
        "https://a.espncdn.com/i/headshots/mlb/players/full/682928.png",
    },
    {
      key: "ops",
      label: "OPS",
      rank: null,
      value: ".950",
      playerId: "p3",
      lastName: "Harper",
      teamAbbrev: "PHI",
      side: "home",
      headshotUrl: null,
    },
  ],
};

describe("MlbGameLeaders", () => {
  it("renders nothing when gameLeaders is null", () => {
    const { container } = render(
      <MlbGameLeaders detail={{ ...mlbScheduledDetail, gameLeaders: null }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("renders nothing when leaders array is empty", () => {
    const { container } = render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: { leaders: [] } }}
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("renders title Game Leaders and three stat cards", () => {
    render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Game Leaders" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-leader-card-hr")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-leader-card-avg")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-leader-card-ops")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-leader-card-hr")).toHaveStyle({
      backgroundColor: mlbScheduledDetail.home.color,
    });
    expect(screen.getByTestId("mlb-game-leader-card-hr")).toHaveClass(
      "rounded-[16px]",
      "border",
      "border-line",
    );
    expect(screen.getByTestId("mlb-game-leader-card-avg")).toHaveStyle({
      backgroundColor: mlbScheduledDetail.away.color,
    });
  });

  it("shows value, rank, last name, team logo, and headshot on each card", () => {
    render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    const hrCard = screen.getByTestId("mlb-game-leader-card-hr");
    expect(hrCard).toHaveTextContent("HR");
    expect(hrCard).toHaveTextContent("42");
    expect(screen.getByTestId("mlb-game-leader-rank-hr")).toHaveTextContent("#1");
    expect(hrCard).toHaveTextContent("Schwarber");
    expect(screen.getByTestId("mlb-game-leader-team-hr")).toHaveTextContent(
      "PHI",
    );
    expect(
      hrCard.querySelector('img[src*="mlbstatic.com/team-logos"]'),
    ).toBeTruthy();
    expect(screen.getByTestId("mlb-game-leader-headshot-hr")).toHaveAttribute(
      "src",
      gameLeadersPayload.leaders[0].headshotUrl,
    );

    const avgCard = screen.getByTestId("mlb-game-leader-card-avg");
    expect(avgCard).toHaveTextContent(".312");
    expect(screen.getByTestId("mlb-game-leader-rank-avg")).toHaveTextContent(
      "#3",
    );
    expect(avgCard).toHaveTextContent("Abrams");
    expect(screen.getByTestId("mlb-game-leader-team-avg")).toHaveTextContent(
      "WSH",
    );
    expect(screen.getByTestId("mlb-game-leader-team-ops")).toHaveTextContent(
      "PHI",
    );
  });

  it("places the team abbreviation under the last name", () => {
    render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    const card = screen.getByTestId("mlb-game-leader-card-hr");
    const lastName = screen.getByText("Schwarber");
    const team = screen.getByTestId("mlb-game-leader-team-hr");
    const headshot = screen.getByTestId("mlb-game-leader-headshot-hr");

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
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    expect(
      screen.queryByTestId("mlb-game-leader-rank-ops"),
    ).not.toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-leader-card-ops")).not.toHaveTextContent(
      "#",
    );
  });

  it("uses initials fallback when headshot is null", () => {
    render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    expect(
      screen.getByTestId("mlb-game-leader-headshot-fallback-ops"),
    ).toHaveTextContent("H");
    expect(
      screen.queryByTestId("mlb-game-leader-headshot-ops"),
    ).not.toBeInTheDocument();
  });

  it("falls back to initials when headshot image fails to load", () => {
    render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    fireEvent.error(screen.getByTestId("mlb-game-leader-headshot-hr"));

    expect(
      screen.getByTestId("mlb-game-leader-headshot-fallback-hr"),
    ).toHaveTextContent("S");
    expect(
      screen.queryByTestId("mlb-game-leader-headshot-hr"),
    ).not.toBeInTheDocument();
  });

  it("keeps a long last name on one line", () => {
    render(
      <MlbGameLeaders
        detail={{
          ...mlbScheduledDetail,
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

    const card = screen.getByTestId("mlb-game-leader-card-hr");
    const name = within(card).getByText("Gilgeous-Alexander");
    expect(card).toHaveClass("min-w-0");
    expect(name).toHaveClass("truncate", "min-w-0", "max-w-full");
    expect(name).toHaveAttribute("title", "Gilgeous-Alexander");
  });

  it("shows the profile headshot without a circular crop", () => {
    render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    const headshot = screen.getByTestId("mlb-game-leader-headshot-hr");
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(
      <MlbGameLeaders
        detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
      />,
    );

    const card = screen.getByTestId("mlb-game-leader-card-hr");
    const photo = screen.getByTestId("mlb-game-leader-photo-hr");
    const headshot = screen.getByTestId("mlb-game-leader-headshot-hr");

    expect(card).toHaveClass("grid-rows-2");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });

  it("links game leader names to the MLB profile when the provider is present", () => {
    render(
      <MemoryRouter>
        <MlbOpenPlayerProvider>
          <MlbGameLeaders
            detail={{ ...mlbScheduledDetail, gameLeaders: gameLeadersPayload }}
          />
        </MlbOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Schwarber" })).toHaveAttribute(
      "href",
      "/mlb/players/kyle-schwarber",
    );
  });
});
