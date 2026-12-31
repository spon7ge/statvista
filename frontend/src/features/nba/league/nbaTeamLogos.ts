import phiSecondaryLogo from "@/assets/nba-philadelphia-76ers-secondary.png";

/** ESPN CDN NBA team logos by standard tricodes. */
const ESPN_LOGO_SLUG: Record<string, string> = {
  ATL: "atl",
  BOS: "bos",
  BKN: "bkn",
  CHA: "cha",
  CHI: "chi",
  CLE: "cle",
  DAL: "dal",
  DEN: "den",
  DET: "det",
  GS: "gs",
  GSW: "gs",
  HOU: "hou",
  IND: "ind",
  LAC: "lac",
  LAL: "lal",
  MEM: "mem",
  MIA: "mia",
  MIL: "mil",
  MIN: "min",
  NO: "no",
  NOP: "no",
  NY: "ny",
  NYK: "ny",
  OKC: "okc",
  ORL: "orl",
  PHI: "phi",
  PHO: "phx",
  PHX: "phx",
  POR: "por",
  SAC: "sac",
  SA: "sa",
  SAS: "sa",
  TOR: "tor",
  UTA: "utah",
  UTAH: "utah",
  WAS: "wsh",
  WSH: "wsh",
};

const LOGO_URL = "https://a.espncdn.com/i/teamlogos/nba/500/{slug}.png";

export function nbaTeamLogoUrl(abbrev: string): string | null {
  const key = abbrev.trim().toUpperCase();
  if (key === "PHI") return phiSecondaryLogo;
  const slug = ESPN_LOGO_SLUG[key];
  return slug ? LOGO_URL.replace("{slug}", slug) : null;
}

/** Keep ESPN marks for other teams; PHI uses the circular logo on red headers. */
export function resolveNbaDisplayLogoUrl(
  abbrev: string,
  fallback: string | null,
): string | null {
  if (abbrev.trim().toUpperCase() === "PHI") return phiSecondaryLogo;
  return fallback;
}
