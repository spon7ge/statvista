export type StatLine = {
  gp: number | null;
  min: number | null;
  pts: number | null;
  reb: number | null;
  ast: number | null;
  stl: number | null;
  blk: number | null;
  tov: number | null;
  fg_pct: number | null;
  fg3m: number | null;
  fg3_pct: number | null;
  ft_pct: number | null;
  pra: number | null;
};

export type GamePlayer = {
  player_key: string;
  espn_athlete_id: string;
  name: string;
  jersey: string | null;
  position: string | null;
  headshot_url: string | null;
  injury_status: string | null;
  season: StatLine | null;
  l5: StatLine | null;
  l10: StatLine | null;
  advanced: Record<string, string | null> | null;
  last_game: {
    date: string;
    opp: string | null;
    pts: number | null;
  } | null;
};

export type GameTeamLeader = {
  key: string;
  label: string;
  value: string;
  last_name: string;
  rank?: number | null;
  player_id?: string;
  headshot_url?: string | null;
};

export type GamePlayersSide = {
  side: "away" | "home";
  team: {
    abbrev: string;
    name: string;
    form: { record: string | null; last_10: string | null; home: string | null; away: string | null };
    allowed: { pts: number | null; pts_rank: number | null };
  };
  leaders: GameTeamLeader[];
  players: GamePlayer[];
};

export type GamePlayers = {
  espn_event_id: string;
  as_of_date: string;
  stats_as_of: {
    fetched_at: string | null;
    through_date: string | null;
    age_hours: number | null;
    stale: boolean;
  };
  away: GamePlayersSide;
  home: GamePlayersSide;
  warnings: string[];
};
