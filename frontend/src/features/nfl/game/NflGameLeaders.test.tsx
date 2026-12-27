import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflGameLeaders } from "./NflGameLeaders";

const detail = buildNflGameDetailFixture({
  status: "scheduled",
  gameLeaders: {
    leaders: [
      {
        key: "pass_yds",
        label: "PASS",
        rank: 1,
        value: "3729",
        playerId: "4432577",
        name: "C.J. Stroud",
        lastName: "Stroud",
        teamAbbrev: "HOU",
        side: "away",
        headshotUrl:
          "https://a.espncdn.com/i/headshots/nfl/players/full/4432577.png",
      },
    ],
  },
});

describe("NflGameLeaders", () => {
  it("shows the profile headshot without a circular crop", () => {
    render(<NflGameLeaders detail={detail} />);

    const headshot = screen.getByTestId("nfl-game-leader-headshot-pass_yds");
    expect(headshot).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nfl/players/full/4432577.png",
    );
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(<NflGameLeaders detail={detail} />);

    const card = screen.getByTestId("nfl-game-leader-card-pass_yds");
    const photo = screen.getByTestId("nfl-game-leader-photo-pass_yds");
    const headshot = screen.getByTestId("nfl-game-leader-headshot-pass_yds");

    expect(card).toHaveClass("grid-rows-2", "rounded-[16px]", "border", "border-line");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });

  it("links the last-name card to the profile using the full name", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflGameLeaders detail={detail} />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
  });

  it("leaves leader names unlinked without the provider", () => {
    render(<NflGameLeaders detail={detail} />);
    expect(screen.getByText("Stroud")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Stroud" })).toBeNull();
  });

  it("keeps a long last name on one line", () => {
    render(
      <NflGameLeaders
        detail={{
          ...detail,
          gameLeaders: {
            leaders: [
              {
                ...detail.gameLeaders!.leaders[0]!,
                name: "Shai Gilgeous-Alexander",
                lastName: "Gilgeous-Alexander",
              },
            ],
          },
        }}
      />,
    );

    const name = screen.getByText("Gilgeous-Alexander");
    expect(name).toHaveClass("truncate", "w-full", "min-w-0", "max-w-full");
    expect(name).toHaveAttribute("title", "Gilgeous-Alexander");
  });
});
