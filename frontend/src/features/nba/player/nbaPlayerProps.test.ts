import { describe, expect, it } from "vitest";
import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { groupPlayerPropLines } from "./nbaPlayerProps";

function row(
  over: Partial<ApiNbaPropBoardRow> & Pick<ApiNbaPropBoardRow, "stat" | "side">,
): ApiNbaPropBoardRow {
  return {
    player_name: "Cooper Flagg",
    player_key: "cooper flagg",
    headshot_url: null,
    team_abbrev: "DAL",
    opponent_abbrev: "SAC",
    home_away: "away",
    market_label: "Over 24.5 Points",
    line: 24.5,
    game_id: "401910200",
    game_start_at: "2099-12-24T03:00:00Z",
    anchor: {
      book: "prizepicks",
      american: -137,
      url: null,
      line: 24.5,
      devig_pct: null,
      over_american: -137,
      under_american: -137,
    },
    books: [],
    fair_pct: null,
    ip_pct: 55,
    opp_def_rank: null,
    opp_def_label: null,
    opp_pace_rank: null,
    opp_pace_label: null,
    hit_l5: null,
    hit_l10: null,
    hit_l15: null,
    hit_h2h: null,
    hits_l10: null,
    hits_h2h: null,
    last10: [],
    season_avg: 26.7,
    l10_avg: null,
    l10_span_days: null,
    l10_missed: null,
    ...over,
  };
}

describe("groupPlayerPropLines", () => {
  it("keeps one line per market with over and under odds", () => {
    const lines = groupPlayerPropLines(
      [
        row({ stat: "points", side: "over" }),
        row({
          stat: "points",
          side: "under",
          market_label: "Under 24.5 Points",
        }),
        row({
          stat: "rebounds",
          side: "over",
          market_label: "Over 6.5 Rebounds",
          line: 6.5,
          season_avg: 6.9,
          anchor: {
            book: "prizepicks",
            american: -137,
            url: null,
            line: 6.5,
            devig_pct: null,
            over_american: -137,
            under_american: -137,
          },
        }),
        row({
          player_name: "Luka Doncic",
          player_key: "luka doncic",
          stat: "points",
          side: "over",
        }),
      ],
      { name: "Cooper Flagg", slug: "cooper-flagg" },
    );
    expect(lines.map((line) => line.stat)).toEqual(["points", "rebounds"]);
    expect(lines[0]).toMatchObject({
      label: "Points",
      line: 24.5,
      overAmerican: -137,
      underAmerican: -137,
      avg: 26.7,
    });
    expect(lines[1]).toMatchObject({
      label: "Rebounds",
      line: 6.5,
      avg: 6.9,
    });
  });
});
