import type { GameStatus } from "@/shared/lib/types";

export type NflGameDetailTeam = {
  id: string;
  abbrev: string;
  name: string;
  score: number | null;
  color: string;
  logoUrl: string | null;
  record: string | null;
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
  fetchedAt: string;
};
