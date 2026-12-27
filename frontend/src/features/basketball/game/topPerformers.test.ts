import { describe, expect, it } from "vitest";
import { buildGameDetailFixture } from "../lib/testFixtures";
import type { GameDetailBoxScore } from "../lib/types";
import { selectTopPerformers } from "./selectTopPerformers";

const columns = ["MIN", "PTS", "REB", "AST"];

function player(
  name: string,
  values: string[],
  extras: { didNotPlay?: boolean; espnAthleteId?: string | null } = {},
) {
  return {
    name,
    didNotPlay: extras.didNotPlay ?? false,
    values,
    espnAthleteId: extras.espnAthleteId ?? null,
  };
}

function detailWith(boxScore: GameDetailBoxScore | null, league: "nba" | "wnba" = "nba") {
  return buildGameDetailFixture({ league, boxScore });
}

describe("selectTopPerformers", () => {
  it("picks the current game's PTS, REB, and AST leaders in that order", () => {
    const cards = selectTopPerformers(
      detailWith({
        columns,
        away: [
          player("Stephen Curry", ["32", "18", "4", "6"], { espnAthleteId: "3975" }),
          player("Draymond Green", ["30", "8", "11", "9"], { espnAthleteId: "6589" }),
        ],
        home: [
          player("Kevin Durant", ["36", "31", "7", "4"], { espnAthleteId: "3202" }),
          player("Devin Booker", ["34", "22", "3", "8"], { espnAthleteId: "3136193" }),
        ],
      }),
    );

    expect(cards.map((card) => card.key)).toEqual(["pts", "reb", "ast"]);
    expect(cards.map((card) => card.label)).toEqual([
      "Points",
      "Rebounds",
      "Assists",
    ]);
    expect(cards[0]).toMatchObject({
      value: "31",
      lastName: "Durant",
      side: "home",
      headshotUrl: "https://a.espncdn.com/i/headshots/nba/players/full/3202.png",
    });
    expect(cards[1]).toMatchObject({
      value: "11",
      lastName: "Green",
      side: "away",
      headshotUrl: "https://a.espncdn.com/i/headshots/nba/players/full/6589.png",
    });
    expect(cards[2]).toMatchObject({
      value: "9",
      lastName: "Green",
      side: "away",
      headshotUrl: "https://a.espncdn.com/i/headshots/nba/players/full/6589.png",
    });
  });

  it("keeps the earlier player when the stat is tied", () => {
    const cards = selectTopPerformers(
      detailWith({
        columns,
        away: [player("Stephen Curry", ["30", "20", "4", "5"])],
        home: [player("Kevin Durant", ["30", "20", "4", "5"])],
      }),
    );

    expect(cards.map((card) => card.lastName)).toEqual(["Curry", "Curry", "Curry"]);
  });

  it("ignores players who did not play", () => {
    const cards = selectTopPerformers(
      detailWith({
        columns,
        away: [player("Stephen Curry", ["", "40", "20", "15"], { didNotPlay: true })],
        home: [player("Kevin Durant", ["30", "12", "6", "3"])],
      }),
    );

    expect(cards.map((card) => card.lastName)).toEqual(["Durant", "Durant", "Durant"]);
    expect(cards[0]?.value).toBe("12");
  });

  it("skips a stat whose column is missing and returns nothing without a box score", () => {
    const partial = selectTopPerformers(
      detailWith({
        columns: ["MIN", "PTS"],
        away: [player("Stephen Curry", ["30", "22"])],
        home: [],
      }),
    );
    expect(partial.map((card) => card.key)).toEqual(["pts"]);

    expect(selectTopPerformers(detailWith(null))).toEqual([]);
    expect(
      selectTopPerformers(
        detailWith({
          columns,
          away: [player("Stephen Curry", ["30", "—", "—", "—"])],
          home: [],
        }),
      ),
    ).toEqual([]);
  });

  it("builds a WNBA headshot from the athlete id", () => {
    const [card] = selectTopPerformers(
      detailWith(
        {
          columns: ["PTS"],
          away: [player("A'ja Wilson", ["28"], { espnAthleteId: "4066457" })],
          home: [],
        },
        "wnba",
      ),
    );

    expect(card?.headshotUrl).toBe(
      "https://a.espncdn.com/i/headshots/wnba/players/full/4066457.png",
    );
    expect(card?.lastName).toBe("Wilson");
  });

  it("uses the last name when the player has a generation suffix", () => {
    const cards = selectTopPerformers(
      detailWith({
        columns,
        away: [player("Scotty Pippen Jr.", ["30", "22", "4", "5"])],
        home: [player("Gary Payton II", ["30", "18", "8", "9"])],
      }),
    );

    expect(cards.map((card) => card.lastName)).toEqual([
      "Pippen",
      "Payton",
      "Payton",
    ]);
  });
});
