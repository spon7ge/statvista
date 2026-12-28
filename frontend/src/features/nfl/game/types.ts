import type { GameStatus } from "@/shared/lib/types";

export type NflGameDetailTeam = {
  id: string;
  abbrev: string;
  name: string;
  score: number | null;
  color: string;
  alternateColor: string | null;
  logoUrl: string | null;
  record: string | null;
  last5: string | null;
};

export type NflGameDetailStarter = {
  jersey: string | null;
  name: string;
  position: string | null;
  gtd: boolean;
};

export type NflGameDetailProjectedStarters = {
  note: string;
  away: NflGameDetailStarter[];
  home: NflGameDetailStarter[];
};

export type NflGameDetailMatchupPrediction = {
  awayWinPct: number;
  homeWinPct: number;
  sourceLabel: string;
};

export type NflGameLeaderCard = {
  key: "pass_yds" | "rush_yds" | "rec_yds";
  label: string;
  rank: number | null;
  value: string;
  playerId: string;
  name: string;
  lastName: string;
  teamAbbrev: string;
  side: "away" | "home";
  headshotUrl: string | null;
};

export type NflGameLeaders = {
  leaders: NflGameLeaderCard[];
};

export type NflHotStreakPlayer = {
  stat: "pass_yds" | "rush_yds" | "rec_yds" | "tackles" | "sacks" | "ints";
  label: string;
  playerId: string | null;
  playerKey: string;
  name: string;
  teamAbbrev: string;
  side: "away" | "home";
  headshotUrl: string | null;
  last3Avg: string;
  seasonAvg: string;
  diff: string;
  games: number[];
};

export type NflHotStreaks = {
  players: NflHotStreakPlayer[];
};

export type NflSeasonTeamStatLine = {
  pts: number | null;
  ypg: number | null;
  passYpg: number | null;
  rushYpg: number | null;
  ptsAllowed: number | null;
  ypgAllowed: number | null;
  passYpgAllowed: number | null;
  rushYpgAllowed: number | null;
  ptsRank: number | null;
  ypgRank: number | null;
  passYpgRank: number | null;
  rushYpgRank: number | null;
  ptsAllowedRank: number | null;
  ypgAllowedRank: number | null;
  passYpgAllowedRank: number | null;
  rushYpgAllowedRank: number | null;
};

export type NflSeasonTeamStatsPair = {
  away: NflSeasonTeamStatLine;
  home: NflSeasonTeamStatLine;
};

export type NflGameDetailInjury = {
  name: string;
  position: string | null;
  status: string;
  detail: string | null;
};

export type NflGameDetailInjuries = {
  away: NflGameDetailInjury[];
  home: NflGameDetailInjury[];
};

export type NflGameDetailOfficial = {
  name: string;
  order: number;
  position: string | null;
};

export type NflGameDetailLineScore = {
  periods: string[];
  away: Array<number | null>;
  home: Array<number | null>;
};

export type NflGameDetailSituation = {
  possessionTeamId: string | null;
  down: number | null;
  distance: number | null;
  yardLine: number | null;
  yardsToEndzone: number | null;
  downDistanceText: string | null;
  possessionText: string | null;
  lastPlayText: string | null;
};

export type NflGameDetailScoringPlay = {
  id: string;
  teamId: string | null;
  text: string;
  period: number;
  clock: string;
  awayScore: number;
  homeScore: number;
};

export type NflGameDetailDrive = {
  id: string;
  teamId: string | null;
  description: string;
  result: string;
  yards: number | null;
  plays: number | null;
  timeElapsed: string | null;
  isScore: boolean;
  isCurrent: boolean;
};

export type NflGameDetailWinProbabilityPoint = {
  id: string;
  period: number;
  clock: string;
  awayScore: number;
  homeScore: number;
  awayWinPct: number;
  homeWinPct: number;
  teamId: string | null;
};

export type NflGameDetailWinProbability = {
  homeWinPct: number;
  timeline: NflGameDetailWinProbabilityPoint[];
};

export type NflGameDetailBoxAthlete = {
  name: string;
  espnAthleteId: string | null;
  headshotUrl: string | null;
  stats: string[];
};

export type NflGameDetailBoxGroup = {
  name: "passing" | "rushing" | "receiving";
  columns: string[];
  athletes: NflGameDetailBoxAthlete[];
};

export type NflGameDetailBoxScore = {
  away: NflGameDetailBoxGroup[];
  home: NflGameDetailBoxGroup[];
};

export type NflGameDetailTeamStat = {
  key: string;
  label: string;
  awayValue: string;
  homeValue: string;
};

export type NflGameDetail = {
  espnEventId: string;
  league: "nfl";
  status: GameStatus;
  statusLabel: string;
  gameDate: string | null;
  kickoff: string | null;
  venue: string | null;
  venueCity: string | null;
  venueState: string | null;
  broadcast: string | null;
  officials: NflGameDetailOfficial[] | null;
  away: NflGameDetailTeam;
  home: NflGameDetailTeam;
  lineScore: NflGameDetailLineScore | null;
  situation: NflGameDetailSituation | null;
  lastPlayText: string | null;
  scoringPlays: NflGameDetailScoringPlay[];
  drives: NflGameDetailDrive[];
  winProbability: NflGameDetailWinProbability | null;
  boxScore: NflGameDetailBoxScore | null;
  teamStats: NflGameDetailTeamStat[];
  matchupPrediction: NflGameDetailMatchupPrediction | null;
  projectedStarters: NflGameDetailProjectedStarters | null;
  seasonTeamStats: NflSeasonTeamStatsPair | null;
  gameLeaders: NflGameLeaders | null;
  hotStreaks: NflHotStreaks | null;
  injuries: NflGameDetailInjuries | null;
  fetchedAt: string;
};
