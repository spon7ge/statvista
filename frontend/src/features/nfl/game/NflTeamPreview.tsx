import { useState } from "react";
import type { ApiNflTeamPreviewResponse } from "@/shared/lib/api";
import { GameSection } from "@/shared/ui/GameSection";
import { NFL_BOARD, NFL_BOARD_FLUSH } from "./nflGameLayout";
import { gamesNflTeamColor } from "../league/nflTeamColors";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import { NflPlayerNameText } from "@/features/nfl/player/openPlayer";

type TeamLeaderCard = {
  key: "pass_yds" | "rush_yds" | "rec_yds" | "sacks" | "tackles";
  label: string;
  rank: number | null;
  value: string;
  playerId: string;
  name: string;
  lastName: string;
  headshotUrl: string | null;
};

type RosterSeasonRow = {
  playerId: string;
  name: string;
  position: string | null;
  gp: number | null;
  passCmp: string | null;
  passAtt: string | null;
  passPct: string | null;
  passAttG: string | null;
  passYds: string | null;
  passAvg: string | null;
  passYdsG: string | null;
  passTd: string | null;
  ints: string | null;
  passRtg: string | null;
  passTdPct: string | null;
  passIntPct: string | null;
  passLng: string | null;
  passSck: string | null;
  passSckYds: string | null;
  rushAtt: string | null;
  rushAttG: string | null;
  rushYds: string | null;
  rushYpc: string | null;
  rushYdsG: string | null;
  rushTd: string | null;
  rushLng: string | null;
  rec: string | null;
  recTgt: string | null;
  recG: string | null;
  recYds: string | null;
  recAvg: string | null;
  recYdsG: string | null;
  recTd: string | null;
  recLng: string | null;
  scrimPlays: string | null;
  scrimYds: string | null;
  tackles: string | null;
  sacks: string | null;
  defTkl: string | null;
  defAst: string | null;
  defComb: string | null;
  defTfl: string | null;
  defPdef: string | null;
  defInt: string | null;
  defIntYds: string | null;
  defIntAvg: string | null;
  defTd: string | null;
  defIntLng: string | null;
};

type TeamPreviewView = {
  leaders: TeamLeaderCard[];
  roster: RosterSeasonRow[];
};

type StatCol = {
  key: string;
  label: string;
  value: (row: RosterSeasonRow) => string | number;
};

const DEFENSE_POSITIONS = new Set([
  "DE",
  "DT",
  "DL",
  "NT",
  "LB",
  "ILB",
  "OLB",
  "MLB",
  "CB",
  "S",
  "FS",
  "SS",
  "DB",
  "EDGE",
]);

const PASSING_COLS: StatCol[] = [
  { key: "gp", label: "GP", value: (row) => cell(row.gp) },
  { key: "cmp", label: "CMP", value: (row) => cell(row.passCmp) },
  { key: "att", label: "ATT", value: (row) => cell(row.passAtt) },
  { key: "pct", label: "PCT", value: (row) => cell(row.passPct) },
  { key: "attg", label: "ATT/G", value: (row) => cell(row.passAttG) },
  { key: "yds", label: "YDS", value: (row) => cell(row.passYds) },
  { key: "avg", label: "AVG", value: (row) => cell(row.passAvg) },
  { key: "ydsg", label: "YDS/G", value: (row) => cell(row.passYdsG) },
  { key: "td", label: "TD", value: (row) => cell(row.passTd) },
  { key: "int", label: "INT", value: (row) => cell(row.ints) },
  { key: "rtg", label: "RTG", value: (row) => cell(row.passRtg) },
  { key: "tdpct", label: "TD%", value: (row) => cell(row.passTdPct) },
  { key: "intpct", label: "INT%", value: (row) => cell(row.passIntPct) },
  { key: "lng", label: "LNG", value: (row) => cell(row.passLng) },
  { key: "sck", label: "SCK", value: (row) => cell(row.passSck) },
  { key: "scky", label: "SCKY", value: (row) => cell(row.passSckYds) },
];

const RUSHING_COLS: StatCol[] = [
  { key: "gp", label: "GP", value: (row) => cell(row.gp) },
  { key: "att", label: "ATT", value: (row) => cell(row.rushAtt) },
  { key: "attg", label: "ATT/G", value: (row) => cell(row.rushAttG) },
  { key: "yds", label: "YDS", value: (row) => cell(row.rushYds) },
  { key: "ypc", label: "YPC", value: (row) => cell(row.rushYpc) },
  { key: "ydsg", label: "YDS/G", value: (row) => cell(row.rushYdsG) },
  { key: "td", label: "TD", value: (row) => cell(row.rushTd) },
  { key: "lng", label: "LNG", value: (row) => cell(row.rushLng) },
  { key: "plyscm", label: "PLY SCM", value: (row) => cell(row.scrimPlays) },
  { key: "ydsscm", label: "YDS SCM", value: (row) => cell(row.scrimYds) },
];

const RECEIVING_COLS: StatCol[] = [
  { key: "gp", label: "GP", value: (row) => cell(row.gp) },
  { key: "rec", label: "REC", value: (row) => cell(row.rec) },
  { key: "trg", label: "TRG", value: (row) => cell(row.recTgt) },
  { key: "recg", label: "REC/G", value: (row) => cell(row.recG) },
  { key: "yds", label: "YDS", value: (row) => cell(row.recYds) },
  { key: "avg", label: "AVG", value: (row) => cell(row.recAvg) },
  { key: "ydsg", label: "YDS/G", value: (row) => cell(row.recYdsG) },
  { key: "td", label: "TD", value: (row) => cell(row.recTd) },
  { key: "lng", label: "LNG", value: (row) => cell(row.recLng) },
  { key: "plyscm", label: "PLY SCM", value: (row) => cell(row.scrimPlays) },
  { key: "ydsscm", label: "YDS SCM", value: (row) => cell(row.scrimYds) },
];

const DEFENSE_COLS: StatCol[] = [
  { key: "gp", label: "GP", value: (row) => cell(row.gp) },
  { key: "tkl", label: "TKL", value: (row) => cell(row.defTkl) },
  { key: "ast", label: "AST", value: (row) => cell(row.defAst) },
  { key: "comb", label: "COMB", value: (row) => cell(row.defComb) },
  { key: "tfl", label: "TFL", value: (row) => cell(row.defTfl) },
  { key: "sck", label: "SCK", value: (row) => cell(row.sacks) },
  { key: "pdef", label: "PDEF", value: (row) => cell(row.defPdef) },
  { key: "int", label: "INT", value: (row) => cell(row.defInt) },
  { key: "yds", label: "YDS", value: (row) => cell(row.defIntYds) },
  { key: "avg", label: "AVG", value: (row) => cell(row.defIntAvg) },
  { key: "td", label: "TD", value: (row) => cell(row.defTd) },
  { key: "lng", label: "LNG", value: (row) => cell(row.defIntLng) },
];

function mapLeader(
  card: ApiNflTeamPreviewResponse["leaders"][number],
): TeamLeaderCard {
  return {
    key: card.key,
    label: card.label,
    rank: card.rank,
    value: card.value,
    playerId: card.player_id,
    name: card.name,
    lastName: card.last_name,
    headshotUrl: card.headshot_url,
  };
}

function mapNflTeamPreview(data: ApiNflTeamPreviewResponse): TeamPreviewView {
  return {
    leaders: data.leaders.map(mapLeader),
    roster: data.roster.map((row) => ({
      playerId: row.player_id,
      name: row.name,
      position: row.position,
      gp: row.gp,
      passCmp: row.pass_cmp,
      passAtt: row.pass_att,
      passPct: row.pass_pct,
      passAttG: row.pass_att_g,
      passYds: row.pass_yds,
      passAvg: row.pass_avg,
      passYdsG: row.pass_yds_g,
      passTd: row.pass_td,
      ints: row.ints,
      passRtg: row.pass_rtg,
      passTdPct: row.pass_td_pct,
      passIntPct: row.pass_int_pct,
      passLng: row.pass_lng,
      passSck: row.pass_sck,
      passSckYds: row.pass_sck_yds,
      rushAtt: row.rush_att,
      rushAttG: row.rush_att_g,
      rushYds: row.rush_yds,
      rushYpc: row.rush_ypc,
      rushYdsG: row.rush_yds_g,
      rushTd: row.rush_td,
      rushLng: row.rush_lng,
      rec: row.rec,
      recTgt: row.rec_tgt,
      recG: row.rec_g,
      recYds: row.rec_yds,
      recAvg: row.rec_avg,
      recYdsG: row.rec_yds_g,
      recTd: row.rec_td,
      recLng: row.rec_lng,
      scrimPlays: row.scrim_plays,
      scrimYds: row.scrim_yds,
      tackles: row.tackles,
      sacks: row.sacks,
      defTkl: row.def_tkl,
      defAst: row.def_ast,
      defComb: row.def_comb,
      defTfl: row.def_tfl,
      defPdef: row.def_pdef,
      defInt: row.def_int,
      defIntYds: row.def_int_yds,
      defIntAvg: row.def_int_avg,
      defTd: row.def_td,
      defIntLng: row.def_int_lng,
    })),
  };
}

function cell(value: string | number | null): string | number {
  return value ?? "–";
}

function numeric(value: string | number | null): number {
  if (value == null || value === "") return 0;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function hasNonZero(value: string | number | null): boolean {
  return numeric(value) !== 0;
}

function isQuarterback(row: RosterSeasonRow): boolean {
  return (row.position ?? "").toUpperCase() === "QB";
}

function isDefender(row: RosterSeasonRow): boolean {
  const position = (row.position ?? "").toUpperCase();
  return (
    DEFENSE_POSITIONS.has(position) ||
    hasNonZero(row.defComb) ||
    hasNonZero(row.tackles) ||
    hasNonZero(row.sacks)
  );
}

function sortByStat(
  rows: RosterSeasonRow[],
  stat: (row: RosterSeasonRow) => number,
): RosterSeasonRow[] {
  return [...rows].sort((left, right) => stat(right) - stat(left));
}

function passingRows(roster: RosterSeasonRow[]): RosterSeasonRow[] {
  return sortByStat(roster.filter(isQuarterback), (row) => numeric(row.passYds));
}

function rushingRows(roster: RosterSeasonRow[]): RosterSeasonRow[] {
  return sortByStat(
    roster.filter(
      (row) => hasNonZero(row.rushYds) || hasNonZero(row.rushTd),
    ),
    (row) => numeric(row.rushYds),
  );
}

function receivingRows(roster: RosterSeasonRow[]): RosterSeasonRow[] {
  return sortByStat(
    roster.filter(
      (row) =>
        hasNonZero(row.rec) || hasNonZero(row.recYds) || hasNonZero(row.recTd),
    ),
    (row) => numeric(row.recYds),
  );
}

function defenseRows(roster: RosterSeasonRow[]): RosterSeasonRow[] {
  return sortByStat(
    roster.filter(isDefender),
    (row) => numeric(row.defComb ?? row.tackles),
  );
}

function colWidth(label: string): string {
  if (label === "PLY SCM" || label === "YDS SCM") return "w-16 shrink-0";
  if (
    label === "YDS" ||
    label === "ATT/G" ||
    label === "YDS/G" ||
    label === "REC/G" ||
    label === "SCKY" ||
    label === "RTG"
  ) {
    return "w-14 shrink-0";
  }
  return "w-12 shrink-0";
}

function TeamLeaderHeadshot({ card }: { card: TeamLeaderCard }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (card.lastName.trim()[0] ?? "?").toUpperCase();

  return (
    <div
      data-testid={`nfl-team-leader-photo-${card.key}`}
      className="flex min-h-0 w-full items-end justify-center"
    >
      {showImg ? (
        <img
          src={card.headshotUrl!}
          alt=""
          data-testid={`nfl-team-leader-headshot-${card.key}`}
          className="h-full w-full object-cover object-bottom"
          onError={() => setImgFailed(true)}
        />
      ) : (
        <span
          data-testid={`nfl-team-leader-headshot-fallback-${card.key}`}
          className="flex h-full w-full items-end justify-center pb-2 text-2xl font-semibold text-c3"
        >
          {initial}
        </span>
      )}
    </div>
  );
}

function TeamLeadersSection({
  leaders,
  accentColor,
}: {
  leaders: TeamLeaderCard[];
  accentColor: string;
}) {
  if (leaders.length === 0) return null;
  const ink = slabInk(accentColor);

  return (
    <GameSection className={`w-full ${NFL_BOARD}`}>
      <h2 className="text-center font-semibold text-c3">Team Leaders</h2>
      <div className="mt-3 grid grid-cols-2 gap-2 @[648px]/game:grid-cols-5">
        {leaders.map((card) => (
          <div
            key={card.key}
            data-testid={`nfl-team-leader-card-${card.key}`}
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
                  data-testid={`nfl-team-leader-rank-${card.key}`}
                  className={`text-[14px] ${ink}`}
                >{`#${card.rank}`}</span>
              ) : null}
              <NflPlayerNameText
                name={card.lastName}
                fullName={card.name}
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

function SeasonStatBox({
  title,
  testId,
  rows,
  cols,
}: {
  title: string;
  testId: string;
  rows: RosterSeasonRow[];
  cols: StatCol[];
}) {
  return (
    <GameSection className={`w-full ${NFL_BOARD_FLUSH}`}>
      <h2 className="px-[13px] py-[9px] font-semibold text-c3">{title}</h2>
      <div data-testid={testId} className="overflow-x-auto px-[13px] pb-[9px]">
        {rows.length === 0 ? (
          <p className="text-[14px] text-c3">No season stats available</p>
        ) : (
          <div className="min-w-max">
            <div className="flex items-baseline gap-3 border-b border-line pb-1.5 text-[14px] tracking-wide text-c3">
              <span className="w-44 shrink-0">Name</span>
              <div className="flex gap-x-3">
                {cols.map((col) => (
                  <span
                    key={col.key}
                    className={`${colWidth(col.label)} whitespace-nowrap text-right uppercase`}
                  >
                    {col.label}
                  </span>
                ))}
              </div>
            </div>
            <ul>
              {rows.map((row) => (
                <li
                  key={row.playerId}
                  className="flex items-baseline gap-3 border-b border-line py-1.5 text-[18px]"
                >
                  <NflPlayerNameText
                    name={row.name}
                    className="w-44 shrink-0 truncate whitespace-nowrap text-c3"
                  />
                  <div className="flex gap-x-3 ">
                    {cols.map((col) => (
                      <span
                        key={`${row.playerId}-${col.key}`}
                        className={`${colWidth(col.label)} text-right tabular-nums text-c3`}
                      >
                        {col.value(row)}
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

export function NflTeamPreview({
  data,
  isPending,
  error,
}: {
  data: ApiNflTeamPreviewResponse | null;
  isPending: boolean;
  error: string | null;
}) {
  if (isPending) {
    return (
      <div data-testid="nfl-team-preview" className="text-[14px] text-c3">
        Loading…
      </div>
    );
  }

  if (error) {
    return (
      <div data-testid="nfl-team-preview" className="text-[14px] text-c3">
        {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div data-testid="nfl-team-preview" className="text-[14px] text-c3">
        No season stats available
      </div>
    );
  }

  const view = mapNflTeamPreview(data);
  const accentColor = gamesNflTeamColor(
    data.team.abbrev,
    "rgba(255,255,255,0.5)",
  );

  return (
    <div data-testid="nfl-team-preview" className="flex flex-col gap-3">
      <TeamLeadersSection leaders={view.leaders} accentColor={accentColor} />
      <SeasonStatBox
        title="Passing"
        testId="nfl-team-passing-table"
        rows={passingRows(view.roster)}
        cols={PASSING_COLS}
      />
      <SeasonStatBox
        title="Rushing"
        testId="nfl-team-rushing-table"
        rows={rushingRows(view.roster)}
        cols={RUSHING_COLS}
      />
      <SeasonStatBox
        title="Receiving"
        testId="nfl-team-receiving-table"
        rows={receivingRows(view.roster)}
        cols={RECEIVING_COLS}
      />
      <SeasonStatBox
        title="Defense"
        testId="nfl-team-defense-table"
        rows={defenseRows(view.roster)}
        cols={DEFENSE_COLS}
      />
    </div>
  );
}
