import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflTopPerformers } from "./NflTopPerformers";

const detail = buildNflGameDetailFixture();
detail.boxScore!.away[0]!.athletes[0]!.headshotUrl =
  "https://a.espncdn.com/i/headshots/nfl/players/full/1.png";

describe("NflTopPerformers", () => {
  it("shows the profile headshot without a circular crop", () => {
    render(<NflTopPerformers detail={detail} />);

    const headshot = screen.getByTestId("nfl-top-performer-headshot-pass");
    expect(headshot).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nfl/players/full/1.png",
    );
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(<NflTopPerformers detail={detail} />);

    const card = screen.getByTestId("nfl-top-performer-card-pass");
    const photo = screen.getByTestId("nfl-top-performer-photo-pass");
    const headshot = screen.getByTestId("nfl-top-performer-headshot-pass");

    expect(card).toHaveClass("grid-rows-2", "rounded-[16px]", "border", "border-line");
    expect(screen.getByTestId("nfl-top-performers")).toHaveClass("nba-board");
    expect(card.parentElement).toHaveClass("grid-cols-2");
    expect(card.parentElement).not.toHaveClass("sm:grid-cols-4");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });

  it("links the last-name card to the profile using the full name", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflTopPerformers detail={detail} />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "DeVito" })).toHaveAttribute(
      "href",
      "/nfl/players/tommy-devito",
    );
  });

  it("leaves top-performer names unlinked without the provider", () => {
    render(<NflTopPerformers detail={detail} />);
    expect(screen.getByText("DeVito")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "DeVito" })).toBeNull();
  });

  it("shows the last name when the performer has a generation suffix", () => {
    render(<NflTopPerformers detail={detail} />);
    expect(
      screen.getByTestId("nfl-top-performer-card-rush"),
    ).toHaveTextContent("Walker");
    expect(screen.queryByText("Walker III")).not.toBeInTheDocument();
    expect(screen.queryByText("III")).not.toBeInTheDocument();
  });

  it("keeps a long last name on one line", () => {
    const longName = buildNflGameDetailFixture();
    longName.boxScore!.away[0]!.athletes[0]!.name = "Shai Gilgeous-Alexander";
    render(<NflTopPerformers detail={longName} />);

    const name = screen.getByText("Gilgeous-Alexander");
    expect(name).toHaveClass("truncate", "w-full", "min-w-0", "max-w-full");
    expect(name).toHaveAttribute("title", "Gilgeous-Alexander");
  });
});
