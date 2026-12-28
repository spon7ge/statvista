import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflPlayFeed } from "./NflPlayFeed";

describe("NflPlayFeed", () => {
  it("defaults to scoring plays newest first", () => {
    render(<NflPlayFeed detail={buildNflGameDetailFixture()} />);

    expect(
      screen.getByRole("button", { name: "Scoring Plays" }),
    ).toHaveAttribute("aria-pressed", "true");
    const cards = screen.getAllByTestId(/nfl-scoring-play-/);
    expect(cards.map((el) => el.getAttribute("data-testid"))).toEqual([
      "nfl-scoring-play-s2",
      "nfl-scoring-play-s1",
    ]);
    expect(cards[0]).toHaveTextContent("Kenneth Walker III 10 Yd Rush");
    expect(cards[0]).toHaveTextContent("10-14");
    expect(cards[0]).toHaveClass("rounded-[16px]", "border", "border-line");
  });

  it("shows drive cards with result and description", async () => {
    const user = userEvent.setup();
    render(<NflPlayFeed detail={buildNflGameDetailFixture()} />);

    await user.click(screen.getByRole("button", { name: "All Drives" }));

    const cards = screen.getAllByTestId(/nfl-drive-card-/);
    expect(cards.map((el) => el.getAttribute("data-testid"))).toEqual([
      "nfl-drive-card-d2",
      "nfl-drive-card-d1",
    ]);
    expect(cards[0]).toHaveTextContent("In progress");
    expect(cards[0]).toHaveTextContent("11 plays, 59 yards, 5:23");
    expect(cards[1]).toHaveTextContent("Punt");
    expect(cards[1]).toHaveTextContent("3 plays, 3 yards, 1:22");
    expect(cards[0]).toHaveClass("rounded-[16px]", "border", "border-line");
  });

  it("stretches across the summary column for scoring plays and drives", async () => {
    const user = userEvent.setup();
    render(
      <div className="flex min-w-0 flex-col">
        <NflPlayFeed detail={buildNflGameDetailFixture()} />
      </div>,
    );

    const feed = screen.getByTestId("nfl-play-feed");
    expect(feed).not.toHaveClass("self-start");
    await user.click(screen.getByRole("button", { name: "All Drives" }));
    expect(screen.getAllByTestId(/nfl-drive-card-/)).toHaveLength(2);
    expect(feed).not.toHaveClass("self-start");
  });

  it("shows empty copy when there are no scoring plays or drives", async () => {
    const user = userEvent.setup();
    render(
      <NflPlayFeed
        detail={buildNflGameDetailFixture({ scoringPlays: [], drives: [] })}
      />,
    );

    expect(screen.getByText("No scoring plays")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "All Drives" }));
    expect(screen.getByText("No drives available")).toBeInTheDocument();
  });
});
