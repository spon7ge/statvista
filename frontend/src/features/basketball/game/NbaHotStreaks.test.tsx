import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { buildScheduledDetail } from "../lib/testFixtures";
import type { GameDetailHotStreakPlayer } from "../lib/types";
import { NbaHotStreaks } from "./NbaHotStreaks";

function player(
  overrides: Partial<GameDetailHotStreakPlayer> &
    Pick<GameDetailHotStreakPlayer, "name" | "playerKey">,
): GameDetailHotStreakPlayer {
  return {
    stat: "pts",
    label: "points",
    playerId: "1",
    teamAbbrev: "PHX",
    side: "home",
    headshotUrl: "https://example.test/headshot.png",
    last5Avg: "36.4",
    seasonAvg: "26.5",
    diff: "9.9",
    games: [30, 34, 38, 40, 40],
    ...overrides,
  };
}

const booker = player({
  name: "Devin Booker",
  playerKey: "devin booker",
  teamAbbrev: "PHX",
});
const reaves = player({
  name: "Austin Reaves",
  playerKey: "austin reaves",
  teamAbbrev: "LAL",
  side: "away",
  stat: "ast",
  label: "assists",
  last5Avg: "7.2",
  seasonAvg: "5.2",
  diff: "2.0",
});
const kessler = player({
  name: "Walker Kessler",
  playerKey: "walker kessler",
  teamAbbrev: "UTA",
  stat: "blk",
  label: "blocks",
  last5Avg: "3.6",
  seasonAvg: "2.2",
  diff: "1.4",
});

describe("NbaHotStreaks", () => {
  it("renders nothing for null and for an empty list", () => {
    const { container: emptyNull } = render(
      <NbaHotStreaks
        detail={buildScheduledDetail({ league: "nba", hotStreaks: null })}
      />,
    );
    expect(emptyNull).toBeEmptyDOMElement();

    const { container: emptyList } = render(
      <NbaHotStreaks
        detail={buildScheduledDetail({
          league: "nba",
          hotStreaks: { players: [] },
        })}
      />,
    );
    expect(emptyList).toBeEmptyDOMElement();
  });

  it("renders three players in the given order", () => {
    render(
      <NbaHotStreaks
        detail={buildScheduledDetail({
          league: "nba",
          hotStreaks: { players: [booker, reaves, kessler] },
        })}
      />,
    );

    const box = screen.getByTestId("nba-hot-streaks");
    expect(screen.getByRole("heading", { name: "Hot streaks" })).toBeInTheDocument();
    const names = ["Devin Booker", "Austin Reaves", "Walker Kessler"].map(
      (name) => screen.getByText(name),
    );
    expect(
      names[0]!.compareDocumentPosition(names[1]!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      names[1]!.compareDocumentPosition(names[2]!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(box).toHaveTextContent("36.4");
    expect(box).toHaveTextContent("7.2");
    expect(box).toHaveTextContent("3.6");
    expect(box).toHaveTextContent("season avg: 26.5");
    expect(box).toHaveTextContent("season avg: 5.2");
    expect(box).toHaveTextContent("season avg: 2.2");
    expect(box).not.toHaveTextContent("above the usual");
    expect(screen.getByTestId("nba-hot-streak-cell-2")).toBeInTheDocument();
    expect(screen.getByTestId("nba-hot-streak-cell-3")).toBeInTheDocument();
  });

  it("renders two players with one full-width bottom cell", () => {
    render(
      <NbaHotStreaks
        detail={buildScheduledDetail({
          league: "nba",
          hotStreaks: { players: [booker, reaves] },
        })}
      />,
    );
    expect(screen.getByText("Devin Booker")).toBeInTheDocument();
    expect(screen.getByText("Austin Reaves")).toBeInTheDocument();
    expect(screen.queryByText("Walker Kessler")).not.toBeInTheDocument();
    expect(screen.getByTestId("nba-hot-streak-cell-2")).toBeInTheDocument();
    expect(screen.queryByTestId("nba-hot-streak-cell-3")).not.toBeInTheDocument();
    expect(screen.getByTestId("nba-hot-streak-cell-2").className).not.toMatch(
      /border-l/,
    );
  });

  it("renders one player as the top panel only", () => {
    render(
      <NbaHotStreaks
        detail={buildScheduledDetail({
          league: "nba",
          hotStreaks: { players: [booker] },
        })}
      />,
    );
    expect(screen.getByText("Devin Booker")).toBeInTheDocument();
    expect(screen.queryByTestId("nba-hot-streak-cell-2")).not.toBeInTheDocument();
  });

  it("falls back to the initial when the photo fails", () => {
    render(
      <NbaHotStreaks
        detail={buildScheduledDetail({
          league: "nba",
          hotStreaks: { players: [booker] },
        })}
      />,
    );
    fireEvent.error(screen.getByTestId("nba-hot-streak-headshot-devin booker"));
    expect(
      screen.getByTestId("nba-hot-streak-headshot-fallback-devin booker"),
    ).toHaveTextContent("B");
  });
});
