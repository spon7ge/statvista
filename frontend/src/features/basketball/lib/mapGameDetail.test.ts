import { describe, expect, it } from "vitest";
import phiSecondaryLogo from "@/assets/nba-philadelphia-76ers-secondary.png";
import type { ApiNbaGameDetail, ApiWnbaGameDetail } from "@/shared/lib/api";
import { mapGameDetail } from "./mapGameDetail";

const emptyAdvanced = {
  efg_pct: null,
  efg_pct_rank: null,
  ts_pct: null,
  ts_pct_rank: null,
  ast_pct: null,
  ast_pct_rank: null,
  ast_to: null,
  ast_to_rank: null,
  oreb_pct: null,
  oreb_pct_rank: null,
  dreb_pct: null,
  dreb_pct_rank: null,
  reb_pct: null,
  reb_pct_rank: null,
  tov_pct: null,
  tov_pct_rank: null,
  off_rtg: null,
  off_rtg_rank: null,
  def_rtg: null,
  def_rtg_rank: null,
  net_rtg: null,
  net_rtg_rank: null,
  pace: null,
  pace_rank: null,
  pie: null,
  pie_rank: null,
};

function buildApiDetail(
  overrides: Partial<ApiWnbaGameDetail> = {},
): ApiWnbaGameDetail {
  return {
    espn_event_id: "401749001",
    league: "wnba",
    status: "live",
    status_label: "4:13 - 1st",
    venue: "Mortgage Matchup Center",
    away: {
      id: "away1",
      abbrev: "GS",
      name: "Golden State Valkyries",
      score: 10,
      color: "#37004D",
      logo_url: "https://a.espncdn.com/i/teamlogos/wnba/500-dark/gs.png",
      record: null,
      last_10: null,
    },
    home: {
      id: "home1",
      abbrev: "PHX",
      name: "Phoenix Mercury",
      score: 9,
      color: "#201747",
      logo_url: "https://a.espncdn.com/i/teamlogos/wnba/500-dark/phx.png",
      record: null,
      last_10: null,
    },
    season_team_stats: null,
    game_leaders: null,
    fg_made: 6,
    fg_attempted: 16,
    latest_play: {
      id: "p1",
      clock: "4:29",
      period: 1,
      text: "Laeticia Amihere makes two point shot",
      team_id: "away1",
    },
    shots: [
      {
        id: "s1",
        team_id: "away1",
        player_name: "A. Player",
        made: true,
        x: 25,
        y: 5,
        period: 1,
        clock: "8:00",
      },
    ],
    plays: [
      {
        id: "pl1",
        team_id: "away1",
        period: 1,
        clock: "8:00",
        text: "A. Player makes two point shot",
        scoring: true,
        away_score: 2,
        home_score: 0,
        shooting: true,
      },
    ],
    win_probability: null,
    matchup_prediction: null,
    projected_starters: null,
    season_leaders: null,
    injuries: null,
    box_score: null,
    game_date: null,
    broadcast: null,
    venue_city: null,
    venue_state: null,
    officials: null,
    fetched_at: "2026-07-29T00:00:00Z",
    ...overrides,
  };
}

describe("mapGameDetail", () => {
  it("maps snake_case API fields to camelCase UI fields", () => {
    expect(mapGameDetail(buildApiDetail())).toEqual({
      espnEventId: "401749001",
      league: "wnba",
      status: "live",
      statusLabel: "4:13 - 1st",
      venue: "Mortgage Matchup Center",
      gameDate: null,
      kickoff: null,
      broadcast: null,
      venueCity: null,
      venueState: null,
      officials: null,
      away: {
        id: "away1",
        abbrev: "GS",
        name: "Golden State Valkyries",
        score: 10,
        record: null,
        last10: null,
        color: "#37004D",
        alternateColor: null,
        logoUrl: "https://a.espncdn.com/i/teamlogos/wnba/500-dark/gs.png",
      },
      home: {
        id: "home1",
        abbrev: "PHX",
        name: "Phoenix Mercury",
        score: 9,
        record: null,
        last10: null,
        color: "#E56020",
        alternateColor: null,
        logoUrl: "https://a.espncdn.com/i/teamlogos/wnba/500-dark/phx.png",
      },
      fgMade: 6,
      fgAttempted: 16,
      latestPlay: {
        id: "p1",
        clock: "4:29",
        period: 1,
        text: "Laeticia Amihere makes two point shot",
        teamId: "away1",
      },
      shots: [
        {
          id: "s1",
          teamId: "away1",
          playerName: "A. Player",
          made: true,
          x: 25,
          y: 5,
          period: 1,
          clock: "8:00",
        },
      ],
      plays: [
        {
          id: "pl1",
          teamId: "away1",
          period: 1,
          clock: "8:00",
          text: "A. Player makes two point shot",
          scoring: true,
          awayScore: 2,
          homeScore: 0,
          shooting: true,
        },
      ],
      winProbability: null,
      matchupPrediction: null,
      projectedStarters: null,
      seasonLeaders: null,
      injuries: null,
      lineScore: null,
      boxScore: null,
      seasonTeamStats: null,
      gameLeaders: null,
      hotStreaks: null,
    });
  });

  it("returns null hot streaks for a WNBA payload", () => {
    expect(mapGameDetail(buildApiDetail()).hotStreaks).toBeNull();
  });

  it("maps WNBA hot streaks when the payload includes them", () => {
    const mapped = mapGameDetail(
      buildApiDetail({
        hot_streaks: {
          players: [
            {
              stat: "pts",
              label: "points",
              player_id: "4432831",
              player_key: "aja wilson",
              name: "A'ja Wilson",
              team_abbrev: "LVA",
              side: "away",
              headshot_url: null,
              last5_avg: "28.4",
              season_avg: "24.1",
              diff: "4.3",
              games: [26, 30, 28, 29, 29],
            },
          ],
        },
      }),
    );
    expect(mapped.hotStreaks?.players[0]?.name).toBe("A'ja Wilson");
    expect(mapped.hotStreaks?.players[0]?.last5Avg).toBe("28.4");
  });

  it("maps a null latest_play to null", () => {
    expect(
      mapGameDetail(buildApiDetail({ latest_play: null })).latestPlay,
    ).toBeNull();
  });

  it("maps a null venue through unchanged", () => {
    expect(mapGameDetail(buildApiDetail({ venue: null })).venue).toBeNull();
  });

  it("maps win probability into camelCase detail data", () => {
    const mapped = mapGameDetail(
      buildApiDetail({
        win_probability: {
          summary: "Above the midline favors PHX",
          timeline: [
            {
              id: "p-1",
              period: 1,
              clock: "4:29",
              away_score: 10,
              home_score: 8,
              away_win_pct: 46,
              home_win_pct: 54,
              team_id: "129153",
            },
          ],
          team_stats: [
            {
              key: "field_goal_pct",
              label: "FG%",
              away_value: 41,
              home_value: 49,
              away_display: "14-34(41%)",
              home_display: "18-37(49%)",
            },
          ],
        },
      }),
    );

    expect(mapped.winProbability?.summary).toBe(
      "Above the midline favors PHX",
    );
    expect(mapped.winProbability?.timeline[0]).toEqual({
      id: "p-1",
      period: 1,
      clock: "4:29",
      awayScore: 10,
      homeScore: 8,
      awayWinPct: 46,
      homeWinPct: 54,
      teamId: "129153",
    });
    expect(mapped.winProbability?.teamStats[0]).toEqual({
      key: "field_goal_pct",
      label: "FG%",
      awayValue: 41,
      homeValue: 49,
      awayDisplay: "14-34(41%)",
      homeDisplay: "18-37(49%)",
    });
  });

  it("maps matchup preview fields", () => {
    const mapped = mapGameDetail({
      ...buildApiDetail(),
      matchup_prediction: {
        away_win_pct: 67,
        home_win_pct: 33,
        source_label: "ESPN game projection",
      },
      projected_starters: {
        note: "from each team's last game",
        away: [{ jersey: "1", name: "Natasha Howard", position: "F" }],
        home: [{ jersey: "10", name: "Maria Conde", position: "F" }],
      },
      season_leaders: {
        away: [
          {
            stat: "points",
            label: "Points",
            name: "Olivia Miles",
            value: "19.5",
          },
        ],
        home: [],
      },
      injuries: {
        away: [],
        home: [
          {
            name: "Nyara Sabally",
            position: "F",
            status: "Out",
            detail: "Ribs",
          },
        ],
      },
    });
    expect(mapped.matchupPrediction?.awayWinPct).toBe(67);
    expect(mapped.projectedStarters?.away[0].name).toBe("Natasha Howard");
    expect(mapped.projectedStarters?.away[0].gtd).toBe(false);
    expect(mapped.seasonLeaders?.away[0].stat).toBe("points");
    expect(mapped.injuries?.home[0].detail).toBe("Ribs");
  });

  it("maps gtd true for game-time decision starters", () => {
    const mapped = mapGameDetail({
      ...buildApiDetail(),
      projected_starters: {
        note: "RotoWire expected lineup",
        away: [
          {
            jersey: "14",
            name: "Dominique Malonga",
            position: "C",
            gtd: true,
          },
        ],
        home: [],
      },
    });
    expect(mapped.projectedStarters?.away[0].gtd).toBe(true);
  });

  it("maps null preview fields", () => {
    const mapped = mapGameDetail(buildApiDetail());
    expect(mapped.matchupPrediction).toBeNull();
    expect(mapped.projectedStarters).toBeNull();
    expect(mapped.seasonLeaders).toBeNull();
    expect(mapped.injuries).toBeNull();
  });

  it("resolves team colors to official primaries by abbrev", () => {
    const mapped = mapGameDetail(
      buildApiDetail({
        away: {
          id: "away1",
          abbrev: "GS",
          name: "Golden State Valkyries",
          score: 10,
          color: "#553987",
          logo_url: null,
          record: null,
          last_10: null,
        },
        home: {
          id: "home1",
          abbrev: "PHX",
          name: "Phoenix Mercury",
          score: 9,
          color: "#E56020",
          logo_url: null,
          record: null,
          last_10: null,
        },
      }),
    );
    expect(mapped.away.color).toBe("#37004D");
    expect(mapped.home.color).toBe("#E56020");
  });

  it("resolves NBA team colors with the NBA palette", () => {
    const nbaDetail: ApiNbaGameDetail = {
      ...buildApiDetail(),
      league: "nba",
      away: {
        ...buildApiDetail().away,
        abbrev: "LAL",
        color: "#000000",
      },
      home: {
        ...buildApiDetail().home,
        abbrev: "GSW",
        color: "#000000",
      },
    };

    const mapped = mapGameDetail(nbaDetail);

    expect(mapped.league).toBe("nba");
    expect(mapped.away.color).toBe("#552583");
    expect(mapped.home.color).toBe("#1D428A");
  });

  it("maps Hornets to teal even when ESPN sends purple", () => {
    const nbaDetail: ApiNbaGameDetail = {
      ...buildApiDetail(),
      league: "nba",
      away: {
        ...buildApiDetail().away,
        abbrev: "CHA",
        color: "#1D1160",
        alternate_color: "#1D1160",
      },
      home: {
        ...buildApiDetail().home,
        abbrev: "BOS",
        color: "#007A33",
      },
    };

    const mapped = mapGameDetail(nbaDetail);

    expect(mapped.away.color).toBe("#00788C");
    expect(mapped.home.color).toBe("#007A33");
  });

  it("uses the brighter NBA color when the alternate is lighter", () => {
    const nbaDetail: ApiNbaGameDetail = {
      ...buildApiDetail(),
      league: "nba",
      away: {
        ...buildApiDetail().away,
        abbrev: "BKN",
        color: "#000000",
        alternate_color: "#FFFFFF",
      },
      home: {
        ...buildApiDetail().home,
        abbrev: "LAL",
        color: "#552583",
        alternate_color: "#FDB927",
      },
    };

    const mapped = mapGameDetail(nbaDetail);

    expect(mapped.away.color).toBe("#000000");
    expect(mapped.home.color).toBe("#FDB927");
  });

  it("separates Detroit and Chicago when both brighter colors are red", () => {
    const nbaDetail: ApiNbaGameDetail = {
      ...buildApiDetail(),
      league: "nba",
      away: {
        ...buildApiDetail().away,
        abbrev: "DET",
        color: "#C8102E",
        alternate_color: "#C8102E",
      },
      home: {
        ...buildApiDetail().home,
        abbrev: "CHI",
        color: "#CE1141",
        alternate_color: "#000000",
      },
    };

    const mapped = mapGameDetail(nbaDetail);

    expect(mapped.away.color).toBe("#1D42BA");
    expect(mapped.home.color).toBe("#CE1141");
  });

  it("maps NBA kickoff and alternate team colors", () => {
    const nbaDetail: ApiNbaGameDetail = {
      ...buildApiDetail(),
      league: "nba",
      kickoff: "2026-12-24T00:30Z",
      away: {
        ...buildApiDetail().away,
        abbrev: "HOU",
        color: "#CE1141",
        alternate_color: "#000000",
      },
      home: {
        ...buildApiDetail().home,
        abbrev: "PHI",
        color: "#006BB6",
        alternate_color: "#E01234",
      },
    };

    const mapped = mapGameDetail(nbaDetail);

    expect(mapped.kickoff).toBe("2026-12-24T00:30Z");
    expect(mapped.away.alternateColor).toBe("#000000");
    expect(mapped.home.alternateColor).toBe("#E01234");
  });

  it("uses the circular 76ers logo on NBA game detail", () => {
    const nbaDetail: ApiNbaGameDetail = {
      ...buildApiDetail(),
      league: "nba",
      away: {
        ...buildApiDetail().away,
        abbrev: "HOU",
        logo_url: "https://a.espncdn.com/i/teamlogos/nba/500-dark/hou.png",
      },
      home: {
        ...buildApiDetail().home,
        abbrev: "PHI",
        logo_url: "https://a.espncdn.com/i/teamlogos/nba/500/phi.png",
      },
    };

    const mapped = mapGameDetail(nbaDetail);

    expect(mapped.away.logoUrl).toBe(
      "https://a.espncdn.com/i/teamlogos/nba/500-dark/hou.png",
    );
    expect(mapped.home.logoUrl).toBe(phiSecondaryLogo);
  });

  it("maps null logo_url to null logoUrl", () => {
    const mapped = mapGameDetail(
      buildApiDetail({
        away: {
          id: "away1",
          abbrev: "GS",
          name: "Golden State Valkyries",
          score: 10,
          color: "#37004D",
          logo_url: null,
          record: null,
          last_10: null,
        },
      }),
    );
    expect(mapped.away.logoUrl).toBeNull();
  });

  it("maps record, last10, seasonTeamStats, and gameLeaders", () => {
    const view = mapGameDetail(
      buildApiDetail({
        away: {
          id: "away1",
          abbrev: "LVA",
          name: "Las Vegas Aces",
          score: null,
          color: "#000000",
          logo_url: null,
          record: "22-8",
          last_10: "7-3",
        },
        home: {
          id: "home1",
          abbrev: "NY",
          name: "New York Liberty",
          score: null,
          color: "#86CEBC",
          logo_url: null,
          record: "20-10",
          last_10: "6-4",
        },
        season_team_stats: {
          away: {
            ...emptyAdvanced,
            efg_pct: "54.0",
            efg_pct_rank: 8,
            pts: 92,
            pts_rank: 3,
            fg_pct: ".460",
            fg_pct_rank: 4,
            fg3_pct: ".350",
            fg3_pct_rank: 5,
            ft_pct: ".820",
            ft_pct_rank: 2,
            reb: 34,
            reb_rank: 6,
            ast: 22,
            ast_rank: 7,
            stl: 8,
            stl_rank: 8,
            blk: 4,
            blk_rank: 9,
            to: 13,
            to_rank: 10,
          },
          home: {
            ...emptyAdvanced,
            pts: 88,
            pts_rank: 5,
            fg_pct: ".440",
            fg_pct_rank: 8,
            fg3_pct: ".330",
            fg3_pct_rank: 9,
            ft_pct: ".790",
            ft_pct_rank: 6,
            reb: 36,
            reb_rank: 3,
            ast: 20,
            ast_rank: 10,
            stl: 7,
            stl_rank: 11,
            blk: 5,
            blk_rank: 4,
            to: 14,
            to_rank: 12,
          },
        },
        game_leaders: {
          leaders: [
            {
              key: "ppg",
              label: "PPG",
              rank: 1,
              value: "26.6",
              player_id: "9",
              last_name: "Wilson",
              team_abbrev: "LVA",
              side: "away",
              headshot_url: null,
            },
          ],
        },
      }),
    );

    expect(view.away.record).toBe("22-8");
    expect(view.away.last10).toBe("7-3");
    expect(view.seasonTeamStats?.away.pts).toBe(92);
    expect(view.seasonTeamStats?.away.efgPct).toBe("54.0");
    expect(view.seasonTeamStats?.away.efgPctRank).toBe(8);
    expect(view.seasonTeamStats?.home.efgPct).toBeNull();
    expect(view.gameLeaders?.leaders[0].key).toBe("ppg");
  });

  it("maps null season_team_stats and game_leaders to null", () => {
    const mapped = mapGameDetail(buildApiDetail());
    expect(mapped.seasonTeamStats).toBeNull();
    expect(mapped.gameLeaders).toBeNull();
    expect(mapped.away.record).toBeNull();
    expect(mapped.away.last10).toBeNull();
  });

  it("maps game info date, broadcast, venue location, and officials", () => {
    const mapped = mapGameDetail({
      ...buildApiDetail(),
      game_date: "2026-08-10",
      broadcast: "USA",
      venue: "Climate Pledge Arena",
      venue_city: "Seattle",
      venue_state: "WA",
      officials: [
        { name: "Fatou Cissoko-Stephens", order: 1 },
        { name: "Ken Jones", order: 2 },
      ],
    });
    expect(mapped.gameDate).toBe("2026-08-10");
    expect(mapped.broadcast).toBe("USA");
    expect(mapped.venueCity).toBe("Seattle");
    expect(mapped.venueState).toBe("WA");
    expect(mapped.officials).toEqual([
      { name: "Fatou Cissoko-Stephens", order: 1 },
      { name: "Ken Jones", order: 2 },
    ]);
  });
});
