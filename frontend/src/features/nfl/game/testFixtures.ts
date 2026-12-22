import type { NflGameDetail } from "./types";

export function buildNflGameDetailFixture(
  overrides: Partial<NflGameDetail> = {},
): NflGameDetail {
  return {
    espnEventId: "401873139",
    league: "nfl",
    status: "live",
    statusLabel: "Q3 7:40",
    gameDate: "2026-12-22",
    venue: "Arrowhead Stadium",
    venueCity: "Kansas City",
    venueState: "MO",
    broadcast: "ESPN / ABC",
    officials: [
      { name: "Shawn Smith", order: 5, position: "Referee" },
      { name: "Jeff Seeman", order: 1, position: "Line Judge" },
    ],
    away: {
      id: "17",
      abbrev: "NE",
      name: "New England Patriots",
      score: 13,
      color: "#002a5c",
      logoUrl: null,
      record: "7-6",
      last5: null,
    },
    home: {
      id: "12",
      abbrev: "KC",
      name: "Kansas City Chiefs",
      score: 14,
      color: "#e31837",
      logoUrl: null,
      record: "9-4",
      last5: null,
    },
    lineScore: {
      periods: ["1", "2", "3"],
      away: [7, 6, 0],
      home: [7, 7, 0],
    },
    situation: {
      possessionTeamId: "12",
      down: 2,
      distance: 7,
      yardLine: 87,
      yardsToEndzone: 13,
      downDistanceText: "2nd & 7 at NE 13",
      possessionText: "NE 13",
      lastPlayText: "K.Walker up the middle to NE 13 for 3 yards (G.Jacas).",
    },
    lastPlayText: "K.Walker up the middle to NE 13 for 3 yards (G.Jacas).",
    scoringPlays: [
      {
        id: "s1",
        teamId: "17",
        text: "Eli Raridon 49 Yd pass from Tommy DeVito (Andy Borregales Kick)",
        period: 1,
        clock: "9:49",
        awayScore: 7,
        homeScore: 0,
      },
      {
        id: "s2",
        teamId: "12",
        text: "Kenneth Walker III 10 Yd Rush (Justin Tucker Kick)",
        period: 2,
        clock: "8:51",
        awayScore: 10,
        homeScore: 14,
      },
    ],
    drives: [
      {
        id: "d1",
        teamId: "17",
        description: "3 plays, 3 yards, 1:22",
        result: "Punt",
        yards: 3,
        plays: 3,
        timeElapsed: "1:22",
        isScore: false,
        isCurrent: false,
      },
      {
        id: "d2",
        teamId: "12",
        description: "11 plays, 59 yards, 5:23",
        result: "In progress",
        yards: 59,
        plays: 11,
        timeElapsed: "5:23",
        isScore: false,
        isCurrent: true,
      },
    ],
    winProbability: {
      homeWinPct: 86,
      timeline: [
        {
          id: "wp1",
          period: 1,
          clock: "15:00",
          awayScore: 0,
          homeScore: 0,
          awayWinPct: 40,
          homeWinPct: 60,
          teamId: null,
        },
        {
          id: "wp2",
          period: 3,
          clock: "7:40",
          awayScore: 13,
          homeScore: 14,
          awayWinPct: 14,
          homeWinPct: 86,
          teamId: "12",
        },
      ],
    },
    boxScore: {
      away: [
        {
          name: "passing",
          columns: ["C/ATT", "YDS", "AVG", "TD", "INT", "SACKS", "RTG"],
          athletes: [
            {
              name: "Tommy DeVito",
              espnAthleteId: "1",
              headshotUrl: null,
              stats: ["11/17", "130", "7.6", "1", "0", "2-11", "107.5"],
            },
          ],
        },
        {
          name: "rushing",
          columns: ["CAR", "YDS", "AVG", "TD", "LONG"],
          athletes: [
            {
              name: "Rhamondre Stevenson",
              espnAthleteId: "2",
              headshotUrl: null,
              stats: ["14", "55", "3.9", "0", "15"],
            },
          ],
        },
        {
          name: "receiving",
          columns: ["REC", "YDS", "AVG", "TD", "LONG", "TGTS"],
          athletes: [
            {
              name: "Eli Raridon",
              espnAthleteId: "3",
              headshotUrl: null,
              stats: ["2", "61", "30.5", "1", "49", "4"],
            },
          ],
        },
      ],
      home: [
        {
          name: "passing",
          columns: ["C/ATT", "YDS", "AVG", "TD", "INT", "SACKS", "RTG"],
          athletes: [
            {
              name: "Patrick Mahomes",
              espnAthleteId: "4",
              headshotUrl: null,
              stats: ["7/15", "66", "4.4", "0", "0", "1-0", "59.3"],
            },
          ],
        },
        {
          name: "rushing",
          columns: ["CAR", "YDS", "AVG", "TD", "LONG"],
          athletes: [
            {
              name: "Kenneth Walker III",
              espnAthleteId: "5",
              headshotUrl: null,
              stats: ["21", "109", "5.2", "2", "12"],
            },
          ],
        },
        {
          name: "receiving",
          columns: ["REC", "YDS", "AVG", "TD", "LONG", "TGTS"],
          athletes: [
            {
              name: "Travis Kelce",
              espnAthleteId: "6",
              headshotUrl: null,
              stats: ["3", "38", "12.7", "0", "19", "5"],
            },
          ],
        },
      ],
    },
    teamStats: [
      { key: "first_downs", label: "1st Downs", awayValue: "10", homeValue: "15" },
      { key: "total_yards", label: "Total Yards", awayValue: "199", homeValue: "195" },
      { key: "passing", label: "Passing", awayValue: "119", homeValue: "66" },
      { key: "rushing", label: "Rushing", awayValue: "80", homeValue: "129" },
      { key: "comp_att", label: "Comp/Att", awayValue: "11/17", homeValue: "7/15" },
      { key: "third_down", label: "3rd down", awayValue: "6-10", homeValue: "2-6" },
      { key: "red_zone", label: "Red Zone", awayValue: "0-1", homeValue: "2-2" },
      { key: "turnovers", label: "Turnovers", awayValue: "1", homeValue: "0" },
      { key: "penalties", label: "Penalties", awayValue: "5-30", homeValue: "1-10" },
      { key: "possession", label: "Possession", awayValue: "17:47", homeValue: "19:33" },
    ],
    matchupPrediction: null,
    projectedStarters: null,
    seasonTeamStats: null,
    gameLeaders: null,
    injuries: null,
    fetchedAt: "2026-12-21T19:00:00-08:00",
    ...overrides,
  };
}
