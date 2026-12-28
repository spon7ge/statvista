import { describe, expect, it } from "vitest";
import type { ApiNflGameDetail } from "@/shared/lib/api";
import { mapNflGameDetail } from "./mapNflGameDetail";

function buildApiDetail(
  overrides: Partial<ApiNflGameDetail> = {},
): ApiNflGameDetail {
  return {
    espn_event_id: "401873140",
    league: "nfl",
    status: "scheduled",
    status_label: "8:15 PM ET",
    game_date: "2026-12-24",
    kickoff: "2026-12-25T01:15:00Z",
    venue: "Lincoln Financial Field",
    venue_city: "Philadelphia",
    venue_state: "Pennsylvania",
    broadcast: "Prime Video",
    officials: null,
    last_play_text: null,
    away: {
      id: "34",
      abbrev: "HOU",
      name: "Houston Texans",
      score: null,
      color: "#021018",
      alternate_color: "#eb0028",
      logo_url: null,
      record: "5-9",
      last_5: "2-3",
    },
    home: {
      id: "21",
      abbrev: "PHI",
      name: "Philadelphia Eagles",
      score: null,
      color: "#06424d",
      alternate_color: "#000000",
      logo_url: null,
      record: "4-10",
      last_5: "2-3",
    },
    line_score: null,
    situation: null,
    scoring_plays: [],
    drives: [],
    win_probability: null,
    box_score: null,
    team_stats: [],
    matchup_prediction: null,
    projected_starters: null,
    season_team_stats: null,
    game_leaders: null,
    hot_streaks: null,
    injuries: null,
    fetched_at: "2026-12-24T00:00:00Z",
    ...overrides,
  };
}

describe("mapNflGameDetail", () => {
  it("uses the brighter team color for Games contrast", () => {
    const mapped = mapNflGameDetail(buildApiDetail());
    expect(mapped.away.color).toBe("#eb0028");
    expect(mapped.home.color).toBe("#06424d");
    expect(mapped.away.alternateColor).toBe("#eb0028");
    expect(mapped.home.alternateColor).toBe("#000000");
  });

  it("separates Commanders and Vikings when both brighter colors are gold", () => {
    const mapped = mapNflGameDetail(
      buildApiDetail({
        away: {
          id: "28",
          abbrev: "WSH",
          name: "Washington Commanders",
          score: 17,
          color: "#5a1414",
          alternate_color: "#ffb612",
          logo_url: null,
          record: "7-7-1",
          last_5: null,
        },
        home: {
          id: "16",
          abbrev: "MIN",
          name: "Minnesota Vikings",
          score: 10,
          color: "#4f2683",
          alternate_color: "#ffc62f",
          logo_url: null,
          record: "10-5",
          last_5: null,
        },
      }),
    );

    expect(mapped.away.color).toBe("#ffb612");
    expect(mapped.home.color).toBe("#4f2683");
  });

  it("maps game-leader full name beside last name", () => {
    const mapped = mapNflGameDetail(
      buildApiDetail({
        game_leaders: {
          leaders: [
            {
              key: "pass_yds",
              label: "PASS",
              rank: 1,
              value: "3729",
              player_id: "4432577",
              name: "C.J. Stroud",
              last_name: "Stroud",
              team_abbrev: "HOU",
              side: "away",
              headshot_url: null,
            },
          ],
        },
      }),
    );

    expect(mapped.gameLeaders?.leaders[0]).toMatchObject({
      name: "C.J. Stroud",
      lastName: "Stroud",
    });
  });

  it("maps NFL hot streaks when the payload includes them", () => {
    const mapped = mapNflGameDetail(
      buildApiDetail({
        hot_streaks: {
          players: [
            {
              stat: "rec_yds",
              label: "receiving yards",
              player_id: "1",
              player_key: "nico collins",
              name: "Nico Collins",
              team_abbrev: "HOU",
              side: "away",
              headshot_url: null,
              last3_avg: "128.0",
              season_avg: "84.0",
              diff: "44.0",
              games: [120, 131, 133],
            },
          ],
        },
      }),
    );
    expect(mapped.hotStreaks?.players[0]?.name).toBe("Nico Collins");
    expect(mapped.hotStreaks?.players[0]?.last3Avg).toBe("128.0");
  });
});
