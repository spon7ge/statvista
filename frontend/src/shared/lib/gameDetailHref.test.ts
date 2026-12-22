import { describe, expect, it } from "vitest";
import { gameDetailHref } from "@/shared/lib/gameDetailHref";

describe("gameDetailHref", () => {
  it("returns WNBA espn path", () => {
    expect(
      gameDetailHref({
        league: "wnba",
        espnEventId: "401",
        mlbGamePk: null,
      }),
    ).toBe("/games/401");
  });

  it("returns MLB stub path", () => {
    expect(
      gameDetailHref({
        league: "mlb",
        espnEventId: null,
        mlbGamePk: "824971",
      }),
    ).toBe("/mlb/games/824971");
  });

  it("returns null for NBA / missing ids", () => {
    expect(
      gameDetailHref({ league: "nba", espnEventId: null, mlbGamePk: null }),
    ).toBeNull();
  });

  it("returns /nba/games/:id for NBA when espnEventId is set", () => {
    expect(
      gameDetailHref({
        league: "nba",
        espnEventId: "401810001",
        mlbGamePk: null,
      }),
    ).toBe("/nba/games/401810001");
  });

  it("returns /nfl/games/:id for live NFL games", () => {
    expect(
      gameDetailHref({
        league: "nfl",
        espnEventId: "401873139",
        mlbGamePk: null,
        status: "live",
      }),
    ).toBe("/nfl/games/401873139");
  });

  it("returns /nfl/games/:id for halftime NFL games", () => {
    expect(
      gameDetailHref({
        league: "nfl",
        espnEventId: "401873139",
        mlbGamePk: null,
        status: "halftime",
      }),
    ).toBe("/nfl/games/401873139");
  });

  it("returns /nfl/games/:id for scheduled NFL games", () => {
    expect(
      gameDetailHref({
        league: "nfl",
        espnEventId: "401772001",
        mlbGamePk: null,
        status: "scheduled",
      }),
    ).toBe("/nfl/games/401772001");
  });

  it("returns /nfl/games/:id for final NFL games", () => {
    expect(
      gameDetailHref({
        league: "nfl",
        espnEventId: "401772001",
        mlbGamePk: null,
        status: "final",
      }),
    ).toBe("/nfl/games/401772001");
  });
});
