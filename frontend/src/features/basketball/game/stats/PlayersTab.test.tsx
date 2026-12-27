import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { GamePlayers } from "./gamePlayers";
import { PlayersTab } from "./PlayersTab";

const players: GamePlayers = {
  espn_event_id: "401910133",
  as_of_date: "2026-12-17",
  stats_as_of: {
    fetched_at: "2026-12-17T00:00:00Z",
    through_date: "2026-12-16",
    age_hours: 2,
    stale: false,
  },
  warnings: [],
  away: {
    side: "away",
    team: {
      abbrev: "OKC",
      name: "Oklahoma City Thunder",
      form: { record: "15-16", last_10: "4-6", home: null, away: null },
      allowed: { pts: 111.4, pts_rank: 11 },
    },
    leaders: [
      {
        key: "ppg",
        label: "PPG",
        value: "31.2",
        last_name: "Gilgeous-Alexander",
        rank: 4,
        player_id: "4278073",
        headshot_url: "https://example.com/shai.png",
      },
    ],
    players: [],
  },
  home: {
    side: "home",
    team: {
      abbrev: "CHA",
      name: "Charlotte Hornets",
      form: { record: "10-20", last_10: "3-7", home: null, away: null },
      allowed: { pts: 118, pts_rank: 22 },
    },
    leaders: [
      {
        key: "ppg",
        label: "PPG",
        value: "19.7",
        last_name: "Miller",
        rank: 40,
        player_id: "4433287",
        headshot_url: null,
      },
    ],
    players: [],
  },
};

vi.mock("@/features/basketball/hooks/useGamePlayers", () => ({
  useGamePlayers: () => ({
    isPending: false,
    isError: false,
    data: players,
  }),
}));

describe("PlayersTab team leaders", () => {
  it("switches teams with one pill and leaves record and last 10 off the pill", () => {
    render(<PlayersTab espnEventId="401910133" />);

    const group = screen.getByRole("group", { name: "Players team" });
    expect(group).toHaveClass("rounded-full", "bg-c2", "p-1");
    expect(group).not.toHaveClass("border");
    expect(group.parentElement).toHaveClass("justify-center");
    const okc = screen.getByRole("button", { name: "OKC" });
    const cha = screen.getByRole("button", { name: "CHA" });
    expect(okc).toHaveClass("rounded-full", "bg-[var(--white)]", "text-c1");
    expect(okc).not.toHaveClass("bg-c4");
    expect(cha).toHaveClass("rounded-full", "text-c3");
    expect(cha).not.toHaveClass("bg-[var(--white)]");
    expect(group).not.toHaveTextContent("15-16");
    expect(group).not.toHaveTextContent("L10");
    expect(screen.queryByText(/Stats through/)).not.toBeInTheDocument();
  });

  it("paints each leader in a team-color card like game leaders", async () => {
    const user = userEvent.setup();
    render(<PlayersTab espnEventId="401910133" />);

    const card = screen.getByTestId("nba-players-leader-card-ppg");
    expect(card).toHaveStyle({ backgroundColor: "#EF3B24" });
    expect(card).toHaveClass("rounded-[16px]", "border", "border-line");
    expect(card).toHaveTextContent("PPG");
    expect(card).toHaveTextContent("31.2");
    expect(card).toHaveTextContent("#4");
    expect(card).toHaveTextContent("Gilgeous-Alexander");
    expect(card.querySelector("span.uppercase")).toHaveClass("uppercase");
    expect(screen.getByTestId("nba-players-leader-headshot-ppg")).toHaveAttribute(
      "src",
      "https://example.com/shai.png",
    );
    expect(card.parentElement).toHaveClass("grid-cols-5");

    await user.click(screen.getByRole("button", { name: "CHA" }));

    expect(screen.getByTestId("nba-players-leader-card-ppg")).toHaveStyle({
      backgroundColor: "#00788C",
    });
    expect(screen.getByTestId("nba-players-leader-card-ppg")).toHaveTextContent(
      "Miller",
    );
    expect(
      screen.getByTestId("nba-players-leader-headshot-fallback-ppg"),
    ).toBeInTheDocument();
  });

  it("shows the profile headshot without a circular crop", () => {
    render(<PlayersTab espnEventId="401910133" />);

    const headshot = screen.getByTestId("nba-players-leader-headshot-ppg");
    expect(headshot).toHaveAttribute("src", "https://example.com/shai.png");
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(<PlayersTab espnEventId="401910133" />);

    const card = screen.getByTestId("nba-players-leader-card-ppg");
    const photo = screen.getByTestId("nba-players-leader-photo-ppg");
    const headshot = screen.getByTestId("nba-players-leader-headshot-ppg");

    expect(card).toHaveClass("grid-rows-2");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });
});
