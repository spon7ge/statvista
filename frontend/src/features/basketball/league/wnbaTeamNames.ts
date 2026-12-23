/** Official nickname, without the city, keyed by common tricodes. */
const WNBA_TEAM_NAMES: Record<string, string> = {
  ATL: "Dream",
  CHI: "Sky",
  CON: "Sun",
  CONN: "Sun",
  DAL: "Wings",
  GS: "Valkyries",
  GSV: "Valkyries",
  IND: "Fever",
  LA: "Sparks",
  LAS: "Sparks",
  LV: "Aces",
  LVA: "Aces",
  MIN: "Lynx",
  NY: "Liberty",
  NYL: "Liberty",
  PDX: "Fire",
  POR: "Fire",
  PHO: "Mercury",
  PHX: "Mercury",
  SEA: "Storm",
  TOR: "Tempo",
  WAS: "Mystics",
  WSH: "Mystics",
};

/** Team nickname for the header. Falls back to the full name when unknown. */
export function wnbaTeamName(abbrev: string, fullName: string): string {
  const key = abbrev.trim().toUpperCase();
  return WNBA_TEAM_NAMES[key] ?? fullName;
}
