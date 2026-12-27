import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { detail } from "../lib/testFixtures";
import { NbaPlayFeed } from "./NbaPlayFeed";

describe("NbaPlayFeed", () => {
  it("lists scoring plays from the most recent play", () => {
    render(<NbaPlayFeed detail={detail} />);
    const cards = screen.getAllByTestId(/nba-play-card-/);
    expect(cards.map((el) => el.getAttribute("data-testid"))).toEqual([
      "nba-play-card-pl3",
      "nba-play-card-pl2",
    ]);
  });

  it("matches the game board border on play cards", () => {
    render(<NbaPlayFeed detail={detail} />);
    expect(screen.getByTestId("nba-play-card-pl2")).toHaveClass(
      "rounded-[16px]",
      "border",
      "border-line",
    );
  });

  it("lists all plays from the most recent play", async () => {
    const user = userEvent.setup();
    render(<NbaPlayFeed detail={detail} />);

    await user.click(screen.getByRole("button", { name: /all plays/i }));

    const cards = screen.getAllByTestId(/nba-play-card-/);
    expect(cards.map((el) => el.getAttribute("data-testid"))).toEqual([
      "nba-play-card-pl3",
      "nba-play-card-pl2",
      "nba-play-card-pl1",
    ]);
  });

  it("lists finished-game scoring plays from earliest to latest", () => {
    render(<NbaPlayFeed detail={{ ...detail, status: "final" }} />);
    const cards = screen.getAllByTestId(/nba-play-card-/);
    expect(cards.map((el) => el.getAttribute("data-testid"))).toEqual([
      "nba-play-card-pl2",
      "nba-play-card-pl3",
    ]);
  });

  it("lists finished-game all plays from earliest to latest", async () => {
    const user = userEvent.setup();
    render(<NbaPlayFeed detail={{ ...detail, status: "final" }} />);

    await user.click(screen.getByRole("button", { name: /all plays/i }));

    const cards = screen.getAllByTestId(/nba-play-card-/);
    expect(cards.map((el) => el.getAttribute("data-testid"))).toEqual([
      "nba-play-card-pl1",
      "nba-play-card-pl2",
      "nba-play-card-pl3",
    ]);
  });
});
