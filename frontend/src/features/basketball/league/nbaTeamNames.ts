/** Official nickname, without the city, keyed by common tricodes. */
const NBA_TEAM_NAMES: Record<string, string> = {
  ATL: "Hawks",
  BKN: "Nets",
  BOS: "Celtics",
  CHA: "Hornets",
  CHI: "Bulls",
  CLE: "Cavaliers",
  DAL: "Mavericks",
  DEN: "Nuggets",
  DET: "Pistons",
  GS: "Warriors",
  GSW: "Warriors",
  HOU: "Rockets",
  IND: "Pacers",
  LAC: "Clippers",
  LAL: "Lakers",
  MEM: "Grizzlies",
  MIA: "Heat",
  MIL: "Bucks",
  MIN: "Timberwolves",
  NO: "Pelicans",
  NOP: "Pelicans",
  NY: "Knicks",
  NYK: "Knicks",
  OKC: "Thunder",
  ORL: "Magic",
  PHI: "76ers",
  PHO: "Suns",
  PHX: "Suns",
  POR: "Trail Blazers",
  SAC: "Kings",
  SA: "Spurs",
  SAS: "Spurs",
  TOR: "Raptors",
  UTA: "Jazz",
  WAS: "Wizards",
  WSH: "Wizards",
};

/** Team nickname for the header. Falls back to the full name when unknown. */
export function nbaTeamName(abbrev: string, fullName: string): string {
  const key = abbrev.trim().toUpperCase();
  return NBA_TEAM_NAMES[key] ?? fullName;
}
