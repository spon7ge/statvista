/** ESPN CDN NFL team logos. nflverse uses LA, JAX, and WAS. */
const ESPN_LOGO_SLUG: Record<string, string> = {
  ARI: "ari",
  ATL: "atl",
  BAL: "bal",
  BUF: "buf",
  CAR: "car",
  CHI: "chi",
  CIN: "cin",
  CLE: "cle",
  DAL: "dal",
  DEN: "den",
  DET: "det",
  GB: "gb",
  HOU: "hou",
  IND: "ind",
  JAX: "jax",
  JAC: "jax",
  KC: "kc",
  LA: "lar",
  LAR: "lar",
  LAC: "lac",
  LV: "lv",
  MIA: "mia",
  MIN: "min",
  NE: "ne",
  NO: "no",
  NYG: "nyg",
  NYJ: "nyj",
  PHI: "phi",
  PIT: "pit",
  SEA: "sea",
  SF: "sf",
  TB: "tb",
  TEN: "ten",
  WAS: "was",
  WSH: "was",
};

const LOGO_URL = "https://a.espncdn.com/i/teamlogos/nfl/500/{slug}.png";

export function nflTeamLogoUrl(abbrev: string): string | null {
  const slug = ESPN_LOGO_SLUG[abbrev.trim().toUpperCase()];
  return slug ? LOGO_URL.replace("{slug}", slug) : null;
}
