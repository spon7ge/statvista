export type NflPositionGroup =
  | "qb"
  | "rb"
  | "wr"
  | "te"
  | "def"
  | "k"
  | "p"
  | "ret"
  | "other";

export type NflStatKind = "count" | "rate";

export type NflStatCell = {
  key: string;
  label: string;
  kind: NflStatKind;
};

export type NflHeaderStat = {
  key: string;
  label: string;
  spoken: string;
  perGame: boolean;
};

type Sample = Record<string, unknown> | null | undefined;

const QB_BASE: NflStatCell[] = [
  { key: "cmp", label: "CMP", kind: "count" },
  { key: "att", label: "ATT", kind: "count" },
  { key: "cmp_pct", label: "CMP%", kind: "rate" },
  { key: "pass_yds", label: "YDS", kind: "count" },
  { key: "pass_td", label: "TD", kind: "count" },
  { key: "ints", label: "INT", kind: "count" },
  { key: "rtg", label: "RTG", kind: "rate" },
];

const QB_RUSH: NflStatCell[] = [
  { key: "rush_att", label: "ATT", kind: "count" },
  { key: "rush_yds", label: "YDS", kind: "count" },
  { key: "rush_td", label: "TD", kind: "count" },
];

const RB_BASE: NflStatCell[] = [
  { key: "rush_att", label: "ATT", kind: "count" },
  { key: "rush_yds", label: "YDS", kind: "count" },
  { key: "avg", label: "AVG", kind: "rate" },
  { key: "rush_td", label: "TD", kind: "count" },
];

const RB_REC: NflStatCell[] = [
  { key: "rec", label: "REC", kind: "count" },
  { key: "rec_yds", label: "YDS", kind: "count" },
  { key: "rec_td", label: "TD", kind: "count" },
];

const WR_BASE: NflStatCell[] = [
  { key: "rec", label: "REC", kind: "count" },
  { key: "tgt", label: "TGT", kind: "count" },
  { key: "rec_yds", label: "YDS", kind: "count" },
  { key: "avg", label: "AVG", kind: "rate" },
  { key: "rec_td", label: "TD", kind: "count" },
];

const WR_RUSH: NflStatCell[] = [
  { key: "rush_att", label: "ATT", kind: "count" },
  { key: "rush_yds", label: "YDS", kind: "count" },
];

const DEF_BASE: NflStatCell[] = [
  { key: "tkl", label: "TKL", kind: "count" },
  { key: "ast", label: "AST", kind: "count" },
  { key: "comb", label: "COMB", kind: "count" },
  { key: "sack", label: "SACK", kind: "count" },
  { key: "tfl", label: "TFL", kind: "count" },
  { key: "pd", label: "PD", kind: "count" },
  { key: "ints", label: "INT", kind: "count" },
];

const K_BASE: NflStatCell[] = [
  { key: "fgm", label: "FGM", kind: "count" },
  { key: "fga", label: "FGA", kind: "count" },
  { key: "fg_pct", label: "FG%", kind: "rate" },
  { key: "lng", label: "LNG", kind: "count" },
  { key: "xpm", label: "XPM", kind: "count" },
  { key: "xpa", label: "XPA", kind: "count" },
  { key: "pts", label: "PTS", kind: "count" },
];

const P_BASE: NflStatCell[] = [
  { key: "punts", label: "Punts", kind: "count" },
  { key: "punt_yds", label: "YDS", kind: "count" },
  { key: "avg", label: "AVG", kind: "rate" },
  { key: "lng", label: "LNG", kind: "count" },
];

const RET_BASE: NflStatCell[] = [
  { key: "ret", label: "RET", kind: "count" },
  { key: "ret_yds", label: "YDS", kind: "count" },
  { key: "ret_td", label: "TD", kind: "count" },
];

const GP_ONLY: NflStatCell[] = [{ key: "gp", label: "GP", kind: "count" }];

const HEADER_STATS: Record<NflPositionGroup, NflHeaderStat[]> = {
  qb: [
    { key: "pass_yds", label: "YDS/G", spoken: "passing yards per game", perGame: true },
    { key: "pass_td", label: "TD/G", spoken: "passing touchdowns per game", perGame: true },
    { key: "rtg", label: "RTG", spoken: "passer rating", perGame: false },
  ],
  rb: [
    { key: "rush_yds", label: "YDS/G", spoken: "rushing yards per game", perGame: true },
    { key: "rush_td", label: "TD/G", spoken: "rushing touchdowns per game", perGame: true },
    { key: "avg", label: "AVG", spoken: "yards per carry", perGame: false },
  ],
  wr: [
    { key: "rec", label: "REC/G", spoken: "receptions per game", perGame: true },
    { key: "rec_yds", label: "YDS/G", spoken: "receiving yards per game", perGame: true },
    { key: "rec_td", label: "TD/G", spoken: "receiving touchdowns per game", perGame: true },
  ],
  te: [
    { key: "rec", label: "REC/G", spoken: "receptions per game", perGame: true },
    { key: "rec_yds", label: "YDS/G", spoken: "receiving yards per game", perGame: true },
    { key: "rec_td", label: "TD/G", spoken: "receiving touchdowns per game", perGame: true },
  ],
  def: [
    { key: "comb", label: "COMB/G", spoken: "combined tackles per game", perGame: true },
    { key: "sack", label: "SACK/G", spoken: "sacks per game", perGame: true },
    { key: "ints", label: "INT/G", spoken: "interceptions per game", perGame: true },
  ],
  k: [
    { key: "fg_pct", label: "FG%", spoken: "field goal percentage", perGame: false },
    { key: "fgm", label: "FGM/G", spoken: "field goals made per game", perGame: true },
    { key: "pts", label: "PTS/G", spoken: "kicking points per game", perGame: true },
  ],
  p: [
    { key: "avg", label: "AVG", spoken: "yards per punt", perGame: false },
    { key: "punt_yds", label: "YDS/G", spoken: "punt yards per game", perGame: true },
    { key: "punts", label: "P/G", spoken: "punts per game", perGame: true },
  ],
  ret: [
    { key: "ret_yds", label: "YDS/G", spoken: "return yards per game", perGame: true },
    { key: "ret", label: "RET/G", spoken: "returns per game", perGame: true },
    { key: "ret_td", label: "TD/G", spoken: "return touchdowns per game", perGame: true },
  ],
  other: [],
};

function asGroup(group: string): NflPositionGroup {
  if (
    group === "qb" ||
    group === "rb" ||
    group === "wr" ||
    group === "te" ||
    group === "def" ||
    group === "k" ||
    group === "p" ||
    group === "ret" ||
    group === "other"
  ) {
    return group;
  }
  return "other";
}

function positive(sample: Sample, key: string): boolean {
  const value = sample?.[key];
  return typeof value === "number" && value > 0;
}

function present(sample: Sample, key: string): boolean {
  return sample?.[key] != null;
}

function baseCells(group: NflPositionGroup): NflStatCell[] {
  if (group === "qb") return QB_BASE;
  if (group === "rb") return RB_BASE;
  if (group === "wr" || group === "te") return WR_BASE;
  if (group === "def") return DEF_BASE;
  if (group === "k") return K_BASE;
  if (group === "p") return P_BASE;
  if (group === "ret") return RET_BASE;
  return [];
}

function extraCells(group: NflPositionGroup, sample: Sample): NflStatCell[] {
  if (group === "qb" && positive(sample, "rush_att")) return QB_RUSH;
  // RB lines omit targets; the backend fills receiving fields only when targets > 0.
  if (group === "rb" && (positive(sample, "tgt") || present(sample, "rec"))) {
    return RB_REC;
  }
  if ((group === "wr" || group === "te") && positive(sample, "rush_att")) {
    return WR_RUSH;
  }
  return [];
}

function puntFieldsExist(sample: Sample): boolean {
  if (!sample) return true;
  return ["punts", "punt_yds", "avg", "lng"].some((key) => sample[key] != null);
}

/** Base labels for a position, without dual-threat extras. */
export function positionStatLabels(group: string): string[] {
  return baseCells(asGroup(group)).map((cell) => cell.label);
}

export function hasCountingStats(group: string): boolean {
  return asGroup(group) !== "other";
}

/** Season, career, and latest cells for one sample. */
export function overviewStatCells(group: string, sample: Sample): NflStatCell[] {
  const resolved = asGroup(group);
  if (resolved === "other") return [];
  // Spec position sets for P and KR/PR start with GP; last five stays on its own columns.
  if (resolved === "p") return [...GP_ONLY, ...P_BASE];
  if (resolved === "ret") return [...GP_ONLY, ...RET_BASE];
  return [...baseCells(resolved), ...extraCells(resolved, sample)];
}

/** Shared table columns: extras appear when any row has the extra counting stat. */
export function tableStatCells(
  group: string,
  rows: Array<Record<string, unknown>>,
): NflStatCell[] {
  const resolved = asGroup(group);
  if (resolved === "other") return [];
  const extras = rows.flatMap((row) => extraCells(resolved, row));
  const seen = new Set<string>();
  const uniqueExtras = extras.filter((cell) => {
    const id = `${cell.key}:${cell.label}`;
    if (seen.has(id)) return false;
    seen.add(id);
    return true;
  });
  if (resolved === "p" && rows.length > 0 && rows.every((row) => !puntFieldsExist(row))) {
    return [];
  }
  return [...baseCells(resolved), ...uniqueExtras];
}

export function lastFiveStatCells(group: string, sample?: Sample): NflStatCell[] {
  const resolved = asGroup(group);
  if (resolved === "qb") {
    return [
      { key: "cmp", label: "CMP", kind: "count" },
      { key: "pass_yds", label: "YDS", kind: "count" },
      { key: "pass_td", label: "TD", kind: "count" },
      { key: "ints", label: "INT", kind: "count" },
    ];
  }
  if (resolved === "rb") {
    return [
      { key: "rush_att", label: "ATT", kind: "count" },
      { key: "rush_yds", label: "YDS", kind: "count" },
      { key: "rush_td", label: "TD", kind: "count" },
      { key: "rec", label: "REC", kind: "count" },
    ];
  }
  if (resolved === "wr" || resolved === "te") {
    return [
      { key: "rec", label: "REC", kind: "count" },
      { key: "rec_yds", label: "YDS", kind: "count" },
      { key: "rec_td", label: "TD", kind: "count" },
      { key: "tgt", label: "TGT", kind: "count" },
    ];
  }
  if (resolved === "def") {
    return [
      { key: "comb", label: "COMB", kind: "count" },
      { key: "sack", label: "SACK", kind: "count" },
      { key: "ints", label: "INT", kind: "count" },
      { key: "pd", label: "PD", kind: "count" },
    ];
  }
  if (resolved === "k") {
    return [
      { key: "fgm", label: "FGM", kind: "count" },
      { key: "fga", label: "FGA", kind: "count" },
      { key: "xpm", label: "XPM", kind: "count" },
      { key: "pts", label: "PTS", kind: "count" },
    ];
  }
  if (resolved === "p") {
    return puntFieldsExist(sample) ? P_BASE : GP_ONLY;
  }
  if (resolved === "ret") {
    if (sample && !present(sample, "ret") && !present(sample, "ret_yds")) {
      return GP_ONLY;
    }
    return RET_BASE;
  }
  return GP_ONLY;
}

export function formatNflStat(
  value: unknown,
  kind: NflStatKind,
  wholeNumbers = false,
): string {
  if (value === null || value === undefined || value === "") return "—";
  const number = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(number)) return "—";
  if (kind === "rate") return number.toFixed(1);
  if (wholeNumbers || Number.isInteger(number)) return String(Math.round(number));
  return String(number);
}

export function sampleValue(sample: Sample, key: string): unknown {
  if (!sample) return null;
  if (key === "gp" && sample.gp == null) return 1;
  return sample[key];
}

export function headerStatCells(group: string): NflHeaderStat[] {
  return HEADER_STATS[asGroup(group)];
}

export function headerStatValue(sample: Sample, stat: NflHeaderStat): number | null {
  if (!sample) return null;
  const raw = sample[stat.key];
  if (typeof raw !== "number" || !Number.isFinite(raw)) return null;
  if (!stat.perGame) return raw;
  const gp = sample.gp;
  if (typeof gp !== "number" || gp <= 0) return null;
  return raw / gp;
}
