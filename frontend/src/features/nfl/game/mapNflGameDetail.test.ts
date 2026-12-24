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
});
