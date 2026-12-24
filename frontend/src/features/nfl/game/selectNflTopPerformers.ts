import type {
  NflGameDetail,
  NflGameDetailBoxAthlete,
  NflGameDetailBoxGroup,
} from "./types";

export type NflTopPerformerKey = "pass" | "rush" | "rec" | "scrimTd";

export type NflTopPerformerCard = {
  key: NflTopPerformerKey;
  label: "Pass Yds" | "Rush Yds" | "Rec Yds" | "Scrim TD";
  value: string;
  name: string;
  lastName: string;
  side: "away" | "home";
  headshotUrl: string | null;
};

type SideAthlete = NflGameDetailBoxAthlete & {
  side: "away" | "home";
};

function lastName(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length <= 1) return name;
  return parts.slice(1).join(" ");
}

function columnIndex(group: NflGameDetailBoxGroup, column: string): number {
  return group.columns.findIndex(
    (label) => label.toUpperCase() === column.toUpperCase(),
  );
}

function numericStat(athlete: NflGameDetailBoxAthlete, index: number): number | null {
  if (index < 0) return null;
  const raw = athlete.stats[index];
  if (raw == null || raw === "") return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

function groupFor(
  groups: NflGameDetailBoxGroup[],
  name: NflGameDetailBoxGroup["name"],
): NflGameDetailBoxGroup | null {
  return groups.find((group) => group.name === name) ?? null;
}

function athletesFor(
  detail: NflGameDetail,
  name: NflGameDetailBoxGroup["name"],
): SideAthlete[] {
  const box = detail.boxScore;
  if (!box) return [];
  const away = groupFor(box.away, name);
  const home = groupFor(box.home, name);
  return [
    ...(away?.athletes.map((athlete) => ({ ...athlete, side: "away" as const })) ??
      []),
    ...(home?.athletes.map((athlete) => ({ ...athlete, side: "home" as const })) ??
      []),
  ];
}

function better(
  current: { athlete: SideAthlete; value: number } | null,
  athlete: SideAthlete,
  value: number,
): { athlete: SideAthlete; value: number } {
  if (!current || value > current.value) return { athlete, value };
  if (value === current.value && athlete.side === "home") {
    return { athlete, value };
  }
  return current;
}

function leaderFromGroup(
  detail: NflGameDetail,
  name: NflGameDetailBoxGroup["name"],
  column: string,
): { athlete: SideAthlete; value: number } | null {
  const box = detail.boxScore;
  if (!box) return null;
  const awayGroup = groupFor(box.away, name);
  const homeGroup = groupFor(box.home, name);
  let best: { athlete: SideAthlete; value: number } | null = null;
  for (const [group, side] of [
    [awayGroup, "away"],
    [homeGroup, "home"],
  ] as const) {
    if (!group) continue;
    const index = columnIndex(group, column);
    for (const athlete of group.athletes) {
      const value = numericStat(athlete, index);
      if (value == null) continue;
      best = better(best, { ...athlete, side }, value);
    }
  }
  return best;
}

function athleteKey(athlete: NflGameDetailBoxAthlete): string {
  return athlete.espnAthleteId?.trim() || athlete.name;
}

function scrimmageTdLeader(
  detail: NflGameDetail,
): { athlete: SideAthlete; value: number } | null {
  const totals = new Map<string, { athlete: SideAthlete; value: number }>();
  for (const name of ["rushing", "receiving"] as const) {
    const box = detail.boxScore;
    if (!box) continue;
    for (const [group, side] of [
      [groupFor(box.away, name), "away"],
      [groupFor(box.home, name), "home"],
    ] as const) {
      if (!group) continue;
      const index = columnIndex(group, "TD");
      for (const athlete of group.athletes) {
        const value = numericStat(athlete, index) ?? 0;
        const key = `${side}:${athleteKey(athlete)}`;
        const current = totals.get(key);
        totals.set(key, {
          athlete: { ...athlete, side },
          value: (current?.value ?? 0) + value,
        });
      }
    }
  }

  let best: { athlete: SideAthlete; value: number } | null = null;
  for (const entry of totals.values()) {
    if (entry.value <= 0) continue;
    best = better(best, entry.athlete, entry.value);
  }
  return best;
}

function headshotUrl(athlete: NflGameDetailBoxAthlete): string | null {
  if (athlete.headshotUrl) return athlete.headshotUrl;
  const id = athlete.espnAthleteId?.trim();
  if (!id) return null;
  return `https://a.espncdn.com/i/headshots/nfl/players/full/${id}.png`;
}

function toCard(
  key: NflTopPerformerKey,
  label: NflTopPerformerCard["label"],
  leader: { athlete: SideAthlete; value: number } | null,
): NflTopPerformerCard | null {
  if (!leader) return null;
  return {
    key,
    label,
    value: String(leader.value),
    name: leader.athlete.name,
    lastName: lastName(leader.athlete.name),
    side: leader.athlete.side,
    headshotUrl: headshotUrl(leader.athlete),
  };
}

export function selectNflTopPerformers(
  detail: NflGameDetail,
): NflTopPerformerCard[] {
  if (!detail.boxScore) return [];
  const hasSkillStats =
    athletesFor(detail, "passing").length > 0 ||
    athletesFor(detail, "rushing").length > 0 ||
    athletesFor(detail, "receiving").length > 0;
  if (!hasSkillStats) return [];

  return [
    toCard("pass", "Pass Yds", leaderFromGroup(detail, "passing", "YDS")),
    toCard("rush", "Rush Yds", leaderFromGroup(detail, "rushing", "YDS")),
    toCard("rec", "Rec Yds", leaderFromGroup(detail, "receiving", "YDS")),
    toCard("scrimTd", "Scrim TD", scrimmageTdLeader(detail)),
  ].filter((card): card is NflTopPerformerCard => card != null);
}
