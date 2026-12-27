import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import {
  periodClockLabel,
  relativeLuminance,
} from "@/features/basketball/game/WnbaPlayFeed";
import { NFL_BOARD } from "./nflGameLayout";
import type {
  NflGameDetail,
  NflGameDetailDrive,
  NflGameDetailScoringPlay,
} from "./types";

type FeedFilter = "scoring" | "drives";

function teamColorFor(detail: NflGameDetail, teamId: string | null): string {
  if (teamId === detail.away.id) return detail.away.color;
  if (teamId === detail.home.id) return detail.home.color;
  return detail.away.color;
}

function teamAbbrevFor(detail: NflGameDetail, teamId: string | null): string {
  if (teamId === detail.away.id) return detail.away.abbrev;
  if (teamId === detail.home.id) return detail.home.abbrev;
  return "";
}

function ScoringCard({
  detail,
  play,
}: {
  detail: NflGameDetail;
  play: NflGameDetailScoringPlay;
}) {
  const backgroundColor = teamColorFor(detail, play.teamId);
  const lightCard = relativeLuminance(backgroundColor) > 0.45;
  const primary = lightCard ? "text-black" : "text-c3";
  const secondary = lightCard ? "text-black/55" : "text-c3";

  return (
    <li
      data-testid={`nfl-scoring-play-${play.id}`}
      className="rounded-[16px] border border-line px-4 py-3"
      style={{ backgroundColor }}
    >
      <div className="flex items-start justify-between gap-3">
        <p className={`min-w-0 flex-1 text-[15px] font-semibold leading-snug ${primary}`}>
          {play.text}
        </p>
        <span className={`shrink-0 text-[13px] font-medium tabular-nums ${primary}`}>
          {periodClockLabel(play.period, play.clock)}
        </span>
      </div>
      <div className="mt-1.5 flex items-start justify-end">
        <span className={`text-[13px] font-medium tabular-nums ${secondary}`}>
          {play.awayScore}-{play.homeScore}
        </span>
      </div>
    </li>
  );
}

function DriveCard({
  detail,
  drive,
}: {
  detail: NflGameDetail;
  drive: NflGameDetailDrive;
}) {
  const backgroundColor = teamColorFor(detail, drive.teamId);
  const lightCard = relativeLuminance(backgroundColor) > 0.45;
  const primary = lightCard ? "text-black" : "text-c3";
  const secondary = lightCard ? "text-black/55" : "text-c3";
  const abbrev = teamAbbrevFor(detail, drive.teamId);

  return (
    <li
      data-testid={`nfl-drive-card-${drive.id}`}
      className="rounded-[16px] border border-line px-4 py-3"
      style={{ backgroundColor }}
    >
      <div className="flex items-start justify-between gap-3">
        <p className={`min-w-0 flex-1 text-[15px] font-semibold leading-snug ${primary}`}>
          {abbrev ? `${abbrev} · ${drive.result}` : drive.result}
        </p>
      </div>
      <p className={`mt-1.5 text-[13px] leading-snug ${secondary}`}>
        {drive.description}
      </p>
    </li>
  );
}

export function NflPlayFeed({ detail }: { detail: NflGameDetail }) {
  const [filter, setFilter] = useState<FeedFilter>("scoring");
  const liveOrder = detail.status === "live" || detail.status === "halftime";
  const scoringPlays = liveOrder
    ? [...detail.scoringPlays].reverse()
    : detail.scoringPlays;
  const drives = liveOrder ? [...detail.drives].reverse() : detail.drives;

  return (
    <GameSection className={`${NFL_BOARD} h-fit self-start`} data-testid="nfl-play-feed">
      <div className="mb-3 flex justify-center">
        <div
          className="flex rounded-full bg-c2 p-1"
          role="group"
          aria-label="Play filter"
        >
          <button
            type="button"
            onClick={() => setFilter("scoring")}
            aria-pressed={filter === "scoring"}
            className={`rounded-full px-4 py-1.5 text-[14px] font-semibold transition-colors ${
              filter === "scoring"
                ? "bg-[var(--white)] text-c1"
                : "text-c3 hover:text-c4"
            }`}
          >
            Scoring Plays
          </button>
          <button
            type="button"
            onClick={() => setFilter("drives")}
            aria-pressed={filter === "drives"}
            className={`rounded-full px-4 py-1.5 text-[14px] font-semibold transition-colors ${
              filter === "drives"
                ? "bg-[var(--white)] text-c1"
                : "text-c3 hover:text-c4"
            }`}
          >
            All Drives
          </button>
        </div>
      </div>
      {filter === "scoring" ? (
        scoringPlays.length === 0 ? (
          <p className="text-[15px] text-c3">No scoring plays</p>
        ) : (
          <ul className="space-y-2">
            {scoringPlays.map((play) => (
              <ScoringCard key={play.id} detail={detail} play={play} />
            ))}
          </ul>
        )
      ) : drives.length === 0 ? (
        <p className="text-[15px] text-c3">No drives available</p>
      ) : (
        <ul className="space-y-2">
          {drives.map((drive) => (
            <DriveCard key={drive.id} detail={detail} drive={drive} />
          ))}
        </ul>
      )}
    </GameSection>
  );
}
