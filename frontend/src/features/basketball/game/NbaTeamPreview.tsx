import { useState } from "react";
import type { ApiNbaTeamPreviewResponse } from "@/shared/lib/api";
import { GameSection } from "@/shared/ui/GameSection";
import { NBA_BOARD, NBA_BOARD_FLUSH } from "./nbaGameLayout";
import { gamesNbaTeamColor } from "../league/nbaTeamColors";
import { PlayerNameText } from "./stats/openPlayer";
import { slabInk } from "./WnbaPlayFeed";

type TeamLeaderCard = {
  key: "ppg" | "rpg" | "apg" | "bpg" | "spg";
  label: string;
  rank: number | null;
  value: string;
  playerId: string;
  lastName: string;
  name?: string;
  headshotUrl: string | null;
};

type RosterSeasonRow = {
  playerId: string;
  name: string;
  jersey: string | null;
  position: string | null;
  gp: number | null;
  gs: number | null;
  min: string | null;
  pts: string | null;
  reb: string | null;
  ast: string | null;
  stl: string | null;
  blk: string | null;
  fgm: string | null;
  fga: string | null;
  fgPct: string | null;
  fg3m: string | null;
  fg3a: string | null;
  fg3Pct: string | null;
  ftm: string | null;
  fta: string | null;
  ftPct: string | null;
  tsPct: string | null;
  oreb: string | null;
  dreb: string | null;
  to: string | null;
  pf: string | null;
};

type TeamPreviewView = {
  leaders: TeamLeaderCard[];
  roster: RosterSeasonRow[];
};

const ROSTER_COLS = [
  "GP",
  "GS",
  "MIN",
  "PTS",
  "REB",
  "AST",
  "STL",
  "BLK",
  "FGM",
  "FGA",
  "FG%",
  "3PM",
  "3PA",
  "3P%",
  "FTM",
  "FTA",
  "FT%",
  "TS%",
  "OREB",
  "DREB",
  "TOV",
  "PF",
] as const;

function mapLeader(
  card: ApiNbaTeamPreviewResponse["leaders"][number],
): TeamLeaderCard {
  return {
    key: card.key,
    label: card.label,
    rank: card.rank,
    value: card.value,
    playerId: card.player_id,
    lastName: card.last_name,
    name: card.name,
    headshotUrl: card.headshot_url,
  };
}

function mapNbaTeamPreview(data: ApiNbaTeamPreviewResponse): TeamPreviewView {
  return {
    leaders: data.leaders.map(mapLeader),
    roster: data.roster.map((row) => ({
      playerId: row.player_id,
      name: row.name,
      jersey: row.jersey,
      position: row.position,
      gp: row.gp,
      gs: row.gs,
      min: row.min,
      pts: row.pts,
      reb: row.reb,
      ast: row.ast,
      stl: row.stl,
      blk: row.blk,
      fgm: row.fgm,
      fga: row.fga,
      fgPct: row.fg_pct,
      fg3m: row.fg3m,
      fg3a: row.fg3a,
      fg3Pct: row.fg3_pct,
      ftm: row.ftm,
      fta: row.fta,
      ftPct: row.ft_pct,
      tsPct: row.ts_pct,
      oreb: row.oreb,
      dreb: row.dreb,
      to: row.to,
      pf: row.pf,
    })),
  };
}

function cell(value: string | number | null): string | number {
  return value ?? "–";
}

function rosterValues(row: RosterSeasonRow): Array<string | number> {
  return [
    cell(row.gp),
    cell(row.gs),
    cell(row.min),
    cell(row.pts),
    cell(row.reb),
    cell(row.ast),
    cell(row.stl),
    cell(row.blk),
    cell(row.fgm),
    cell(row.fga),
    cell(row.fgPct),
    cell(row.fg3m),
    cell(row.fg3a),
    cell(row.fg3Pct),
    cell(row.ftm),
    cell(row.fta),
    cell(row.ftPct),
    cell(row.tsPct),
    cell(row.oreb),
    cell(row.dreb),
    cell(row.to),
    cell(row.pf),
  ];
}

function colWidth(col: string): string {
  if (col === "MIN" || col === "FG%" || col === "3P%" || col === "FT%" || col === "TS%") {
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
      data-testid={`nba-team-leader-photo-${card.key}`}
      className="flex min-h-0 w-full items-end justify-center"
    >
      {showImg ? (
        <img
          src={card.headshotUrl!}
          alt=""
          data-testid={`nba-team-leader-headshot-${card.key}`}
          className="h-full w-full object-cover object-bottom"
          onError={() => setImgFailed(true)}
        />
      ) : (
        <span
          data-testid={`nba-team-leader-headshot-fallback-${card.key}`}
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
    <GameSection className={`w-full ${NBA_BOARD}`}>
      <h2 className="text-center font-semibold text-c3">Team Leaders</h2>
      <div className="mt-3 grid grid-cols-2 gap-2 @[648px]/game:grid-cols-5">
        {leaders.map((card) => (
          <div
            key={card.key}
            data-testid={`nba-team-leader-card-${card.key}`}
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
                  data-testid={`nba-team-leader-rank-${card.key}`}
                  className={`text-[14px] ${ink}`}
                >{`#${card.rank}`}</span>
              ) : null}
              <PlayerNameText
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

function RosterTable({ rows }: { rows: RosterSeasonRow[] }) {
  return (
    <GameSection className={`w-full ${NBA_BOARD_FLUSH}`}>
      <h2 className="px-[13px] py-[9px] font-semibold text-c3">Season averages</h2>
      <div data-testid="nba-team-roster-table" className="overflow-x-auto px-[13px] pb-[9px]">
        {rows.length === 0 ? (
          <p className="text-[14px] text-c3">No season stats available</p>
        ) : (
          <div className="min-w-max">
            <div className="flex items-baseline gap-3 border-b border-line pb-1.5 text-[14px] tracking-wide text-c3">
              <span className="w-44 shrink-0">Name</span>
              <div className="flex gap-x-3">
                {ROSTER_COLS.map((col) => (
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
              {rows.map((row) => (
                <li
                  key={row.playerId}
                  className="flex items-baseline gap-3 border-b border-line py-1.5 text-[18px]"
                >
                  <PlayerNameText
                    name={row.name}
                    className="w-44 shrink-0 truncate whitespace-nowrap text-c3"
                  />
                  <div className="flex gap-x-3 ">
                    {rosterValues(row).map((value, colIndex) => (
                      <span
                        key={`${row.playerId}-${ROSTER_COLS[colIndex]}`}
                        className={`${colWidth(ROSTER_COLS[colIndex]!)} text-right tabular-nums text-c3`}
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

export function NbaTeamPreview({
  data,
  isPending,
  error,
}: {
  data: ApiNbaTeamPreviewResponse | null;
  isPending: boolean;
  error: string | null;
}) {
  if (isPending) {
    return (
      <div data-testid="nba-team-preview" className="text-[14px] text-c3">
        Loading…
      </div>
    );
  }

  if (error) {
    return (
      <div data-testid="nba-team-preview" className="text-[14px] text-c3">
        {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div data-testid="nba-team-preview" className="text-[14px] text-c3">
        No season stats available
      </div>
    );
  }

  const view = mapNbaTeamPreview(data);
  const accentColor = gamesNbaTeamColor(
    data.team.abbrev,
    "rgba(255,255,255,0.5)",
  );

  return (
    <div data-testid="nba-team-preview" className="flex flex-col gap-3">
      <TeamLeadersSection leaders={view.leaders} accentColor={accentColor} />
      <RosterTable rows={view.roster} />
    </div>
  );
}
