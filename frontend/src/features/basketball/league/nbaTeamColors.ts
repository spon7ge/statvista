import { brighterTeamColor } from "@/shared/lib/brighterTeamColor";

/** Official NBA primary brand colors by common tricodes. */
const NBA_TEAM_COLORS: Record<string, string> = {
  ATL: "#E03A3E",
  BKN: "#000000",
  BOS: "#007A33",
  CHA: "#1D1160",
  CHI: "#CE1141",
  CLE: "#860038",
  DAL: "#00538C",
  DEN: "#0E2240",
  DET: "#C8102E",
  GS: "#1D428A",
  GSW: "#1D428A",
  HOU: "#CE1141",
  IND: "#002D62",
  LAC: "#C8102E",
  LAL: "#552583",
  MEM: "#5D76A9",
  MIA: "#98002E",
  MIL: "#00471B",
  MIN: "#0C2340",
  NO: "#0C2340",
  NOP: "#0C2340",
  NY: "#006BB6",
  NYK: "#006BB6",
  OKC: "#007AC1",
  ORL: "#0077C0",
  PHI: "#006BB6",
  PHO: "#1D1160",
  PHX: "#1D1160",
  POR: "#E03A3E",
  SAC: "#5A2D81",
  SA: "#C4CED4",
  SAS: "#C4CED4",
  TOR: "#CE1141",
  UTA: "#002B5C",
  WAS: "#002B5C",
  WSH: "#002B5C",
};

/** Official NBA secondary brand colors by common tricodes. */
const NBA_TEAM_SECONDARY_COLORS: Record<string, string> = {
  ATL: "#C1D32F",
  BKN: "#FFFFFF",
  BOS: "#BA9653",
  CHA: "#00788C",
  CHI: "#000000",
  CLE: "#FDBB30",
  DAL: "#B8C4CA",
  DEN: "#FEC524",
  DET: "#1D42BA",
  GS: "#FFC72C",
  GSW: "#FFC72C",
  HOU: "#000000",
  IND: "#FDBB30",
  LAC: "#1D428A",
  LAL: "#FDB927",
  MEM: "#12173F",
  MIL: "#EEE1C6",
  MIN: "#78BE20",
  NO: "#C8102E",
  NOP: "#C8102E",
  NY: "#F58426",
  NYK: "#F58426",
  OKC: "#EF3B24",
  ORL: "#C4CED4",
  PHI: "#ED174C",
  PHO: "#E56020",
  PHX: "#E56020",
  POR: "#000000",
  SAC: "#63727A",
  SA: "#000000",
  SAS: "#000000",
  TOR: "#000000",
  UTA: "#F9A01B",
  WAS: "#E31837",
  WSH: "#E31837",
};

/** Prefer the official primary when known; otherwise keep the API color. */
export function resolveNbaTeamColor(abbrev: string, fallback: string): string {
  const key = abbrev.trim().toUpperCase();
  return NBA_TEAM_COLORS[key] ?? fallback;
}

export function nbaTeamSecondaryColor(abbrev: string): string | null {
  return NBA_TEAM_SECONDARY_COLORS[abbrev.trim().toUpperCase()] ?? null;
}

/** Brighter of the official primary and secondary, for marks on dark gray. */
export function gamesNbaTeamColor(abbrev: string, fallback: string): string {
  const key = abbrev.trim().toUpperCase();
  return brighterTeamColor(
    resolveNbaTeamColor(abbrev, fallback),
    NBA_TEAM_SECONDARY_COLORS[key] ?? null,
  );
}
