import { useState } from "react";
import type { ApiMlbTeamPreviewResponse } from "@/shared/lib/api";
import { GameSection } from "@/shared/ui/GameSection";
import { MLB_BOARD, MLB_BOARD_FLUSH } from "./mlbGameLayout";
import { gamesMlbTeamColor } from "../league/mlbTeamColors";
import { mlbSlabInk } from "./mlbGameLayout";
import { MlbPlayerNameText } from "@/features/mlb/player/openPlayer";

type TeamLeaderCard = {
  key: "hr" | "avg" | "ops" | "era" | "so" | "whip";
  label: string;
  rank: number | null;
  value: string;
  playerId: string;
  lastName: string;
  name?: string | null;
  headshotUrl: string | null;
};

type BatterSeasonRow = {
  playerId: string;
  name: string;
  g: number | null;
  ab: number | null;
  r: number | null;
  h: number | null;
  hr: number | null;
  rbi: number | null;
  bb: number | null;
  so: number | null;
  sb: number | null;
  avg: string | null;
  obp: string | null;
  slg: string | null;
  ops: string | null;
};

type PitcherSeasonRow = {
  playerId: string;
  name: string;
  g: number | null;
  gs: number | null;
  w: number | null;
  l: number | null;
  sv: number | null;
  h: number | null;
  er: number | null;
  bb: number | null;
  so: number | null;
  ip: string | null;
  era: string | null;
  whip: string | null;
};

type TeamPreviewView = {
  battingLeaders: TeamLeaderCard[];
  pitchingLeaders: TeamLeaderCard[];
  battingRoster: BatterSeasonRow[];
  pitchingRoster: PitcherSeasonRow[];
};

const BATTING_COLS = [
  "G",
  "AVG",
  "OBP",
  "SLG",
  "OPS",
  "AB",
  "R",
  "H",
  "HR",
  "RBI",
  "BB",
  "SO",
  "SB",
] as const;

const PITCHING_COLS = [
  "G",
  "GS",
  "W",
  "L",
  "SV",
  "IP",
  "H",
  "ER",
  "BB",
  "SO",
  "ERA",
  "WHIP",
] as const;

function mapLeader(
  card: ApiMlbTeamPreviewResponse["batting_leaders"][number],
): TeamLeaderCard {
  return {
    key: card.key,
    label: card.label,
    rank: card.rank,
    value: card.value,
    playerId: card.player_id,
    lastName: card.last_name,
    name: card.name ?? null,
    headshotUrl: card.headshot_url,
  };
}

function mapMlbTeamPreview(data: ApiMlbTeamPreviewResponse): TeamPreviewView {
  return {
    battingLeaders: data.batting_leaders.map(mapLeader),
    pitchingLeaders: data.pitching_leaders.map(mapLeader),
    battingRoster: data.batting_roster.map((row) => ({
      playerId: row.player_id,
      name: row.name,
      g: row.g,
      ab: row.ab,
      r: row.r,
      h: row.h,
      hr: row.hr,
      rbi: row.rbi,
      bb: row.bb,
      so: row.so,
      sb: row.sb,
      avg: row.avg,
      obp: row.obp,
      slg: row.slg,
      ops: row.ops,
    })),
    pitchingRoster: data.pitching_roster.map((row) => ({
      playerId: row.player_id,
      name: row.name,
      g: row.g,
      gs: row.gs,
      w: row.w,
      l: row.l,
      sv: row.sv,
      h: row.h,
      er: row.er,
      bb: row.bb,
      so: row.so,
      ip: row.ip,
      era: row.era,
      whip: row.whip,
    })),
  };
}

function cell(value: string | number | null): string | number {
  return value ?? "–";
}

function batterValues(row: BatterSeasonRow): Array<string | number> {
  return [
    cell(row.g),
    cell(row.avg),
    cell(row.obp),
    cell(row.slg),
    cell(row.ops),
    cell(row.ab),
    cell(row.r),
    cell(row.h),
    cell(row.hr),
    cell(row.rbi),
    cell(row.bb),
    cell(row.so),
    cell(row.sb),
  ];
}

function pitcherValues(row: PitcherSeasonRow): Array<string | number> {
  return [
    cell(row.g),
    cell(row.gs),
    cell(row.w),
    cell(row.l),
    cell(row.sv),
    cell(row.ip),
    cell(row.h),
    cell(row.er),
    cell(row.bb),
    cell(row.so),
    cell(row.era),
    cell(row.whip),
  ];
}

function colWidth(col: string): string {
  // Fixed widths so the row can exceed the panel and scroll horizontally
  // instead of compressing every stat into the available space.
  if (col === "AVG" || col === "OBP" || col === "SLG" || col === "OPS") {
    return "w-12 shrink-0";
  }
  // IP needs room for triple-digit values ("130.1"); w-11 overflows into Hits
  // and reads like extra decimal places.
  if (col === "IP") {
    return "w-14 shrink-0";
  }
  if (col === "ERA" || col === "WHIP" || col === "RBI") {
    return "w-11 shrink-0";
  }
  return "w-9 shrink-0";
}

function TeamLeaderHeadshot({ card }: { card: TeamLeaderCard }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (card.lastName.trim()[0] ?? "?").toUpperCase();

  return (
    <div
      data-testid={`mlb-team-leader-photo-${card.key}`}
      className="flex min-h-0 w-full items-end justify-center"
    >
      {showImg ? (
        <img
          src={card.headshotUrl!}
          alt=""
          data-testid={`mlb-team-leader-headshot-${card.key}`}
          className="h-full w-full object-cover object-bottom"
          onError={() => setImgFailed(true)}
        />
      ) : (
        <span
          data-testid={`mlb-team-leader-headshot-fallback-${card.key}`}
          className="flex h-full w-full items-end justify-center pb-2 text-2xl font-semibold text-c3"
        >
          {initial}
        </span>
      )}
    </div>
  );
}

function TeamLeadersSection({
  title,
  leaders,
  accentColor,
}: {
  title: string;
  leaders: TeamLeaderCard[];
  accentColor: string;
}) {
  if (leaders.length === 0) return null;
  const ink = mlbSlabInk(accentColor);

  return (
    <GameSection className={`w-full ${MLB_BOARD}`}>
      <h2 className="text-center font-semibold text-c3">
        {title}
      </h2>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {leaders.map((card) => (
          <div
            key={card.key}
            data-testid={`mlb-team-leader-card-${card.key}`}
            className="grid min-h-[220px] min-w-0 grid-rows-2 overflow-hidden rounded-[16px] border border-line text-center"
            style={{ backgroundColor: accentColor }}
          >
            <div className="flex flex-col items-center px-2 pt-2">
              <span className={`text-[14px] font-semibold tracking-wide ${ink}`}>
                {card.label}
              </span>
              <span className={`mt-1 text-[20px] font-semibold tabular-nums ${ink}`}>
                {card.value}
              </span>
              {card.rank != null ? (
                <span
                  data-testid={`mlb-team-leader-rank-${card.key}`}
                  className={`text-[14px] ${ink}`}
                >{`#${card.rank}`}</span>
              ) : null}
              <MlbPlayerNameText
                name={card.lastName}
                fullName={card.name ?? card.lastName}
                title={card.lastName}
                className={`mt-2 block w-full truncate text-[14px] font-semibold uppercase ${ink}`}
              />
            </div>
            <TeamLeaderHeadshot card={card} />
          </div>
        ))}
      </div>
    </GameSection>
  );
}

function SeasonTable({
  title,
  testId,
  columns,
  rows,
  valuesFor,
}: {
  title: string;
  testId: string;
  columns: readonly string[];
  rows: Array<{ playerId: string; name: string }>;
  valuesFor: (index: number) => Array<string | number>;
}) {
  return (
    <GameSection className={`w-full ${MLB_BOARD_FLUSH}`}>
      <h2 className="px-[13px] py-[9px] font-semibold text-c3">{title}</h2>
      <div
        data-testid={testId}
        className="overflow-x-auto px-[13px] pb-[9px]"
      >
        {rows.length === 0 ? (
          <p className="text-[14px] text-c3">No season stats available</p>
        ) : (
          <div className="min-w-max">
            <div className="flex items-baseline gap-3 border-b border-line pb-1.5 text-[14px] tracking-wide text-c3">
              <span className="w-28 shrink-0">PLAYER</span>
              <div className="flex gap-x-2">
                {columns.map((col) => (
                  <span
                    key={col}
                    className={`${colWidth(col)} text-right uppercase`}
                  >
                    {col}
                  </span>
                ))}
              </div>
            </div>
            <ul>
              {rows.map((row, index) => (
                <li
                  key={row.playerId}
                  className="flex items-baseline gap-3 border-b border-line py-1.5 text-[18px]"
                >
                  <span className="w-28 shrink-0 truncate whitespace-nowrap text-c3">
                    <MlbPlayerNameText name={row.name} />
                  </span>
                  <div className="flex gap-x-2 ">
                    {valuesFor(index).map((value, colIndex) => (
                      <span
                        key={`${row.playerId}-${columns[colIndex]}`}
                        className={`${colWidth(columns[colIndex]!)} text-right tabular-nums text-c3`}
                      >
                        {value}
                      </span>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </GameSection>
  );
}

export function MlbTeamPreview({
  data,
  isPending,
  error,
}: {
  data: ApiMlbTeamPreviewResponse | null;
  isPending: boolean;
  error: string | null;
}) {
  if (isPending) {
    return (
      <div data-testid="mlb-team-preview" className="text-[14px] text-c3">
        Loading…
      </div>
    );
  }

  if (error) {
    return (
      <div data-testid="mlb-team-preview" className="text-[14px] text-c3">
        {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div data-testid="mlb-team-preview" className="text-[14px] text-c3">
        No season stats available
      </div>
    );
  }

  const view = mapMlbTeamPreview(data);
  const accentColor = gamesMlbTeamColor(
    data.team.abbrev,
    "rgba(255,255,255,0.5)",
  );

  return (
    <div
      data-testid="mlb-team-preview"
      className="grid grid-cols-1 gap-3 md:grid-cols-2"
    >
      <div className="flex min-w-0 flex-col gap-3">
        <TeamLeadersSection
          title="Team Batting Leaders"
          leaders={view.battingLeaders}
          accentColor={accentColor}
        />
        <SeasonTable
          title="Batting"
          testId="mlb-team-batting-table"
          columns={BATTING_COLS}
          rows={view.battingRoster}
          valuesFor={(index) => batterValues(view.battingRoster[index]!)}
        />
      </div>
      <div className="flex min-w-0 flex-col gap-3">
        <TeamLeadersSection
          title="Team Pitching Leaders"
          leaders={view.pitchingLeaders}
          accentColor={accentColor}
        />
        <SeasonTable
          title="Pitching"
          testId="mlb-team-pitching-table"
          columns={PITCHING_COLS}
          rows={view.pitchingRoster}
          valuesFor={(index) => pitcherValues(view.pitchingRoster[index]!)}
        />
      </div>
    </div>
  );
}
