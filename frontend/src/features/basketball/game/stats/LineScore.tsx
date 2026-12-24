import { useState } from "react";
import { deriveQuarterLinescore } from "../../lib/quarterLinescore";
import type { GameDetail, GameDetailTeam } from "../../lib/types";

function TeamMark({ team }: { team: GameDetailTeam }) {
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

function periodLabel(period: number): string {
  if (period <= 4) return String(period);
  const overtime = period - 4;
  return overtime === 1 ? "OT" : `${overtime}OT`;
}

const REGULATION_QUARTERS = 4;

function padRegulationQuarters(
  periods: string[],
  away: Array<number | null | undefined>,
  home: Array<number | null | undefined>,
): {
  periods: string[];
  away: Array<number | null | undefined>;
  home: Array<number | null | undefined>;
} {
  const nextPeriods = [...periods];
  const nextAway = [...away];
  const nextHome = [...home];
  // Live ESPN lines and play-derived scores only include periods that have started.
  while (nextPeriods.length < REGULATION_QUARTERS) {
    nextPeriods.push(String(nextPeriods.length + 1));
    nextAway.push(null);
    nextHome.push(null);
  }
  return { periods: nextPeriods, away: nextAway, home: nextHome };
}

export function LineScore({ detail }: { detail: GameDetail }) {
  const server = detail.lineScore;
  const derived = server
    ? null
    : deriveQuarterLinescore(detail.plays, detail.away.score, detail.home.score);
  const padded = padRegulationQuarters(
    server?.periods ?? derived?.periods.map((row) => periodLabel(row.period)) ?? [],
    server?.away ?? derived?.periods.map((row) => row.away) ?? [],
    server?.home ?? derived?.periods.map((row) => row.home) ?? [],
  );
  const periods = padded.periods;
  const away = padded.away;
  const home = padded.home;
  const awayTotal =
    detail.away.score ??
    (server ? server.away.reduce<number>((sum, value) => sum + (value ?? 0), 0) : derived?.awayTotal);
  const homeTotal =
    detail.home.score ??
    (server ? server.home.reduce<number>((sum, value) => sum + (value ?? 0), 0) : derived?.homeTotal);

  return (
    <div className="overflow-x-auto" data-testid="nba-line-score">
      <table
        className="w-full min-w-[12rem] border-collapse text-center text-[18px]"
        data-testid="nba-quarter-score-table"
      >
        <thead>
          <tr className="text-c3">
            <th className="w-14 px-1 pb-2 text-left font-medium" scope="col" />
            {periods.map((period) => (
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
              ["away", detail.away, away, awayTotal],
              ["home", detail.home, home, homeTotal],
            ] as const
          ).map(([side, team, periodScores, total]) => (
            <tr key={side}>
              <th scope="row" className="px-1 py-1.5 text-left font-normal">
                <TeamMark team={team} />
              </th>
              {periodScores.map((score, index) => (
                <td key={`${side}-${periods[index] ?? index}`} className="px-1 py-1.5">
                  {cellValue(score)}
                </td>
              ))}
              <td className="px-1.5 py-1.5 font-semibold text-c3">{cellValue(total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
