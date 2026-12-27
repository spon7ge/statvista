import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { NflPlayerNameButton } from "@/features/nfl/player/openPlayer";
import { NFL_BOARD_FLUSH } from "./nflGameLayout";
import type {
  NflGameDetail,
  NflGameDetailBoxGroup,
  NflGameDetailTeam,
} from "./types";

const GROUP_LABEL: Record<NflGameDetailBoxGroup["name"], string> = {
  passing: "Passing",
  rushing: "Rushing",
  receiving: "Receiving",
};

function teamHasRows(groups: NflGameDetailBoxGroup[]): boolean {
  return groups.some((group) => group.athletes.length > 0);
}

function StatTable({ group }: { group: NflGameDetailBoxGroup }) {
  if (group.athletes.length === 0) return null;
  const label = GROUP_LABEL[group.name];
  return (
    <GameSection className={NFL_BOARD_FLUSH}>
      <div className="overflow-x-auto px-[13px] py-[9px]">
        <table
          aria-label={label}
          className="w-max min-w-full border-collapse text-left"
        >
          <caption className="mb-2 text-left text-[18px] font-semibold text-c3">
            {label}
          </caption>
          <thead>
            <tr className="border-b border-line text-[14px] tracking-wide text-c3">
              <th className="sticky left-0 bg-c2 py-1.5 pr-4 text-left font-medium" scope="col">
                Player
              </th>
              {group.columns.map((column) => (
                <th
                  key={column}
                  className="whitespace-nowrap px-1.5 py-1.5 text-right font-medium uppercase"
                  scope="col"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {group.athletes.map((athlete) => (
              <tr
                key={`${group.name}-${athlete.espnAthleteId ?? athlete.name}`}
                className="border-b border-line text-[18px]"
              >
                <th
                  className="sticky left-0 bg-c2 py-1.5 pr-4 text-left font-medium text-c3"
                  scope="row"
                >
                  <NflPlayerNameButton name={athlete.name} />
                </th>
                {athlete.stats.map((value, index) => (
                  <td
                    key={`${athlete.name}-${group.columns[index] ?? index}`}
                    className="whitespace-nowrap px-1.5 py-1.5 text-right tabular-nums text-c3"
                  >
                    {value}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </GameSection>
  );
}

function TeamToggle({
  team,
  selected,
  onSelect,
}: {
  team: NflGameDetailTeam;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={`rounded-full px-3 py-1.5 text-[14px] font-semibold transition-colors ${
        selected ? "bg-[var(--white)] text-c1" : "text-c3 hover:text-c4"
      }`}
      onClick={onSelect}
    >
      {team.name}
    </button>
  );
}

export function NflBoxScore({ detail }: { detail: NflGameDetail }) {
  const boxScore = detail.boxScore;
  const awayHasRows = teamHasRows(boxScore?.away ?? []);
  const homeHasRows = teamHasRows(boxScore?.home ?? []);
  const [side, setSide] = useState<"away" | "home">(
    awayHasRows ? "away" : "home",
  );

  if (!boxScore || (!awayHasRows && !homeHasRows)) {
    return <div data-testid="nfl-box-score">Boxscore unavailable</div>;
  }

  const groups = side === "away" ? boxScore.away : boxScore.home;

  return (
    <div data-testid="nfl-box-score" className="space-y-3">
      <div className="flex justify-center">
        <div
          role="group"
          aria-label="Box score team"
          className="flex rounded-full bg-c2 p-1"
        >
          {awayHasRows ? (
            <TeamToggle
              team={detail.away}
              selected={side === "away"}
              onSelect={() => setSide("away")}
            />
          ) : null}
          {homeHasRows ? (
            <TeamToggle
              team={detail.home}
              selected={side === "home"}
              onSelect={() => setSide("home")}
            />
          ) : null}
        </div>
      </div>
      <div className="space-y-4">
        {groups.map((group) => (
          <StatTable key={group.name} group={group} />
        ))}
      </div>
    </div>
  );
}
