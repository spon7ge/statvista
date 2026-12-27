import { brighterTeamColor } from "@/shared/lib/brighterTeamColor";

/** Official WNBA primary brand colors by common tricodes. */
const WNBA_TEAM_COLORS: Record<string, string> = {
  ATL: "#E31837",
  CHI: "#5091CD",
  CON: "#E03A3E",
  CONN: "#E03A3E",
  DAL: "#C4D600",
  GS: "#37004D",
  GSV: "#37004D",
  IND: "#E03A3E",
  LA: "#552583",
  LAS: "#552583",
  LV: "#C8102E",
  LVA: "#C8102E",
  MIN: "#236192",
  NY: "#86CEBC",
  NYL: "#86CEBC",
  PHO: "#201747",
  PHX: "#201747",
  SEA: "#2C5234",
  TOR: "#B4975A",
  WAS: "#0C2340",
  WSH: "#0C2340",
};

const FALLBACK = "rgba(255,255,255,0.5)";

export function teamColor(abbrev: string): string {
  const key = abbrev.trim().toUpperCase();
  return WNBA_TEAM_COLORS[key] ?? FALLBACK;
}

/** Official WNBA secondary brand colors by common tricodes. */
const WNBA_TEAM_SECONDARY_COLORS: Record<string, string> = {
  ATL: "#418FDE",
  CHI: "#FFD520",
  CON: "#0A2240",
  CONN: "#0A2240",
  DAL: "#002B5C",
  GS: "#FFC72C",
  GSV: "#FFC72C",
  IND: "#002D62",
  LA: "#FDB927",
  LAS: "#FDB927",
  LV: "#000000",
  LVA: "#000000",
  MIN: "#78BE20",
  NY: "#000000",
  NYL: "#000000",
  PHO: "#E56020",
  PHX: "#E56020",
  SEA: "#FBE122",
  TOR: "#000000",
  WAS: "#E31837",
  WSH: "#E31837",
};

/** Prefer the official primary when known; otherwise keep the API/fallback color. */
export function resolveWnbaTeamColor(abbrev: string, fallback: string): string {
  const key = abbrev.trim().toUpperCase();
  return WNBA_TEAM_COLORS[key] ?? fallback;
}

export function wnbaTeamSecondaryColor(abbrev: string): string | null {
  return WNBA_TEAM_SECONDARY_COLORS[abbrev.trim().toUpperCase()] ?? null;
}

/** Brighter of the official primary and secondary, for marks on dark gray. */
export function gamesWnbaTeamColor(abbrev: string): string {
  const key = abbrev.trim().toUpperCase();
  return brighterTeamColor(
    teamColor(abbrev),
    WNBA_TEAM_SECONDARY_COLORS[key] ?? null,
  );
}
