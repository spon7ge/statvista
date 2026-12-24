import { describe, expect, it } from "vitest";
import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { groupPlayerPropLines } from "./nflPlayerProps";

function row(
  over: Partial<ApiNbaPropBoardRow> &
    Pick<ApiNbaPropBoardRow, "player_name" | "stat" | "line">,
): ApiNbaPropBoardRow {
  return {
    player_key: over.player_name.toLowerCase(),
    headshot_url: null,
    team_abbrev: "HOU",
    opponent_abbrev: "PHI",
    home_away: "away",
    market_label: `Over ${over.line} ${over.stat}`,
    side: "over",
    game_id: "401873140",
    game_start_at: "2099-12-25T01:15:00Z",
    anchor: {
      book: "prizepicks",
      american: -137,
      url: null,
      line: over.line,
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
    season_avg: 248.1,
    l10_avg: null,
    l10_span_days: null,
    l10_missed: null,
    ...over,
  };
}

describe("groupPlayerPropLines", () => {
  it("keeps only this player's unstarted props", () => {
    const lines = groupPlayerPropLines(
      [
        row({ player_name: "C.J. Stroud", stat: "passing_yards", line: 245.5 }),
        row({ player_name: "Nico Collins", stat: "receiving_yards", line: 70.5 }),
      ],
      { name: "C.J. Stroud", slug: "cj-stroud" },
    );
    expect(lines.map((line) => line.stat)).toEqual(["passing_yards"]);
  });

  it("labels NFL canonical stats with readable names", () => {
    const lines = groupPlayerPropLines(
      [row({ player_name: "C.J. Stroud", stat: "passing_yards", line: 245.5 })],
      { name: "C.J. Stroud", slug: "cj-stroud" },
    );
    expect(lines[0]?.label).toBe("Pass Yds");
  });

  it("matches a row whose slug matches the profile", () => {
    const lines = groupPlayerPropLines(
      [
        row({
          player_name: "CJ Stroud",
          player_key: "cj stroud",
          stat: "passing_yards",
          line: 245.5,
        }),
      ],
      { name: "C.J. Stroud", slug: "cj-stroud" },
    );
    expect(lines.map((line) => line.stat)).toEqual(["passing_yards"]);
  });
});
