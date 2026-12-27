import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { NFL_BOARD_FLUSH } from "./nflGameLayout";
import type { NflGameDetail, NflGameDetailTeam } from "./types";

function TeamMark({ team }: { team: NflGameDetailTeam }) {
  const [logoFailed, setLogoFailed] = useState(false);
  return (
    <span className="inline-flex items-center gap-1.5">
      {team.logoUrl && !logoFailed ? (
        <img
          src={team.logoUrl}
          alt=""
          role="presentation"
          className="size-4 shrink-0 object-contain"
          onError={() => setLogoFailed(true)}
        />
      ) : null}
      <span className="font-sans text-[18px] font-semibold tracking-wide text-c3">
        {team.abbrev}
      </span>
    </span>
  );
}

function cellValue(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return String(value);
}

const REGULATION_QUARTERS = 4;

function padRegulationQuarters(
  periods: string[],
  away: Array<number | null>,
  home: Array<number | null>,
): { periods: string[]; away: Array<number | null>; home: Array<number | null> } {
  const nextPeriods = [...periods];
  const nextAway = [...away];
  const nextHome = [...home];
  // Live ESPN linescores only include periods that have started.
  while (nextPeriods.length < REGULATION_QUARTERS) {
    nextPeriods.push(String(nextPeriods.length + 1));
    nextAway.push(null);
    nextHome.push(null);
  }
  return { periods: nextPeriods, away: nextAway, home: nextHome };
}

export function NflQuarterScoreCard({ detail }: { detail: NflGameDetail }) {
  const lineScore = detail.lineScore;
  if (!lineScore) return null;
  const padded = padRegulationQuarters(
    lineScore.periods,
    lineScore.away,
    lineScore.home,
  );

  return (
    <GameSection className={NFL_BOARD_FLUSH} data-testid="nfl-quarter-score-card">
      <div className="overflow-x-auto px-[13px] py-[9px]">
        <table className="w-full min-w-[12rem] border-collapse text-center text-[18px]">
          <thead>
            <tr className="text-c3">
              <th className="w-14 px-1 pb-2 text-left font-medium" scope="col" />
              {padded.periods.map((period) => (
                <th key={period} scope="col" className="px-1 pb-2 font-medium">
                  {period}
                </th>
              ))}
              <th className="px-1.5 pb-2 font-semibold text-c3" scope="col">
                Total
              </th>
            </tr>
          </thead>
          <tbody className="tabular-nums text-c3">
            {(
              [
                ["away", detail.away, padded.away, detail.away.score],
                ["home", detail.home, padded.home, detail.home.score],
              ] as const
            ).map(([side, team, periodScores, total]) => (
              <tr key={side}>
                <th scope="row" className="px-1 py-1.5 text-left font-normal">
                  <TeamMark team={team} />
                </th>
                {periodScores.map((score, index) => (
                  <td
                    key={`${side}-${padded.periods[index] ?? index}`}
                    className="px-1 py-1.5"
                  >
                    {cellValue(score)}
                  </td>
                ))}
                <td className="px-1.5 py-1.5 font-semibold text-c3">
                  {cellValue(total)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </GameSection>
  );
}
