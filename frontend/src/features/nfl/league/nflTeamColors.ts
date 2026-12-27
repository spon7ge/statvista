import { brighterTeamColor } from "@/shared/lib/brighterTeamColor";

/** Official NFL primary brand colors by common tricodes. */
const NFL_TEAM_COLORS: Record<string, string> = {
  ARI: "#97233F",
  ATL: "#A71930",
  BAL: "#241773",
  BUF: "#00338D",
  CAR: "#0085CA",
  CHI: "#0B162A",
  CIN: "#FB4F14",
  CLE: "#311D00",
  DAL: "#003594",
  DEN: "#FB4F14",
  DET: "#0076B6",
  GB: "#203731",
  HOU: "#03202F",
  IND: "#002C5F",
  JAX: "#006778",
  JAC: "#006778",
  KC: "#E31837",
  LA: "#003594",
  LAR: "#003594",
  LAC: "#0080C6",
  LV: "#000000",
  MIA: "#008E97",
  MIN: "#4F2683",
  NE: "#002244",
  NO: "#D3BC8D",
  NYG: "#0B2265",
  NYJ: "#125740",
  PHI: "#004C54",
  PIT: "#FFB612",
  SEA: "#002244",
  SF: "#AA0000",
  TB: "#D50A0A",
  TEN: "#0C2340",
  WAS: "#5A1414",
  WSH: "#5A1414",
};

/** Official NFL secondary brand colors by common tricodes. */
const NFL_TEAM_SECONDARY_COLORS: Record<string, string> = {
  ARI: "#FFB612",
  ATL: "#000000",
  BAL: "#9E7C0C",
  BUF: "#C60C30",
  CAR: "#101820",
  CHI: "#C83803",
  CIN: "#000000",
  CLE: "#FF3C00",
  DAL: "#869397",
  DEN: "#002244",
  DET: "#B0B7BC",
  GB: "#FFB612",
  HOU: "#A71930",
  IND: "#A2AAAD",
  JAX: "#D7A22A",
  JAC: "#D7A22A",
  KC: "#FFB81C",
  LA: "#FFA300",
  LAR: "#FFA300",
  LAC: "#FFC20E",
  LV: "#A5ACAF",
  MIA: "#FC4C02",
  MIN: "#FFC62F",
  NE: "#C60C30",
  NO: "#101820",
  NYG: "#A71930",
  NYJ: "#000000",
  PHI: "#A5ACAF",
  PIT: "#101820",
  SEA: "#69BE28",
  SF: "#B3995D",
  TB: "#FF7900",
  TEN: "#4B92DB",
  WAS: "#FFB612",
  WSH: "#FFB612",
};

/** Prefer the official primary when known; otherwise keep the fallback. */
export function resolveNflTeamColor(abbrev: string, fallback: string): string {
  const key = abbrev.trim().toUpperCase();
  return NFL_TEAM_COLORS[key] ?? fallback;
}

export function nflTeamSecondaryColor(abbrev: string): string | null {
  return NFL_TEAM_SECONDARY_COLORS[abbrev.trim().toUpperCase()] ?? null;
}

/** Brighter of the official primary and secondary, for marks on dark gray. */
export function gamesNflTeamColor(abbrev: string, fallback: string): string {
  const key = abbrev.trim().toUpperCase();
  return brighterTeamColor(
    resolveNflTeamColor(abbrev, fallback),
    NFL_TEAM_SECONDARY_COLORS[key] ?? null,
  );
}
