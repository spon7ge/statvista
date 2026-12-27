import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { MLB_BOARD } from "./mlbGameLayout";
import type { MlbGameDetailView, MlbPlay } from "../lib/types";

type PlayFilter = "scoring" | "all";

function ordinal(inning: number): string {
  const remainder = inning % 100;
  if (remainder >= 11 && remainder <= 13) return `${inning}th`;

  switch (inning % 10) {
    case 1:
      return `${inning}st`;
    case 2:
      return `${inning}nd`;
    case 3:
      return `${inning}rd`;
    default:
      return `${inning}th`;
  }
}

function eventLabel(event: string | null): string | null {
  if (!event) return null;
  return event
    .replace(/[_-]/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

type HalfInningGroup = {
  key: string;
  half: MlbPlay["half"];
  inning: number;
  plays: MlbPlay[];
};

function groupPlaysByHalfInning(plays: MlbPlay[]): HalfInningGroup[] {
  const groups = new Map<string, HalfInningGroup>();

  for (const play of plays) {
    const key = `${play.inning}-${play.half}`;
    const group = groups.get(key);

    if (group) {
      group.plays.push(play);
    } else {
      groups.set(key, {
        key,
        half: play.half,
        inning: play.inning,
        plays: [play],
      });
    }
  }

  return [...groups.values()];
}

function battingTeamColor(
  detail: MlbGameDetailView,
  half: MlbPlay["half"],
): string {
  return half === "top" ? detail.away.color : detail.home.color;
}

function StatcastMetrics({ play }: { play: MlbPlay }) {
  const metrics = [
    play.exitVelo != null ? `${play.exitVelo} mph` : null,
    play.totalDistance != null ? `${play.totalDistance} ft` : null,
    play.launchAngle != null ? `${play.launchAngle}°` : null,
  ].filter((metric): metric is string => metric != null);

  if (metrics.length === 0) return null;

  return (
    <div
      data-testid="mlb-play-ball-info"
      className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[18px] text-c3"
    >
      {metrics.map((metric) => (
        <span key={metric} className="tabular-nums">
          {metric}
        </span>
      ))}
    </div>
  );
}

function PlayRow({
  play,
  isFirst,
  teamColor,
}: {
  play: MlbPlay;
  isFirst: boolean;
  teamColor: string;
}) {
  const event = eventLabel(play.event);
  const batterSummary = play.batterSummary?.trim() || null;

  return (
    <li className={isFirst ? "" : "border-t border-line pt-3"}>
      <p className="text-[18px] text-c3">{play.text}</p>
      {event || batterSummary ? (
        <div className="mt-1.5 flex flex-wrap items-center gap-2">
          {event ? (
            <span
              data-testid="mlb-play-event-pill"
              className="shrink-0 rounded-full bg-[var(--white)] px-2 py-1 text-[14px] font-semibold uppercase tracking-wide"
              style={{ color: teamColor }}
            >
              {event}
            </span>
          ) : null}
          {batterSummary ? (
            <span
              data-testid="mlb-play-batter-summary"
              className="text-[18px] text-c3"
            >
              {batterSummary}
            </span>
          ) : null}
        </div>
      ) : null}
      <StatcastMetrics play={play} />
    </li>
  );
}

function HalfInningCard({
  detail,
  group,
}: {
  detail: MlbGameDetailView;
  group: HalfInningGroup;
}) {
  const title = `${group.half === "top" ? "Top" : "Bottom"} ${ordinal(group.inning)}`;
  const teamColor = battingTeamColor(detail, group.half);

  return (
    <li
      className="overflow-hidden rounded-[16px] border border-line"
      data-testid={`mlb-play-half-${group.half}-${group.inning}`}
      style={{ backgroundColor: teamColor }}
    >
      <div className="bg-black/55 p-3">
        <h3 className="text-[18px] font-medium uppercase tracking-wide text-c3">
          {title}
        </h3>
        <ul className="mt-3 space-y-3">
          {group.plays.map((play, index) => (
            <PlayRow
              key={play.id}
              play={play}
              isFirst={index === 0}
              teamColor={teamColor}
            />
          ))}
        </ul>
      </div>
    </li>
  );
}

export function MlbFinalPlayFeed({
  detail,
}: {
  detail: MlbGameDetailView;
}) {
  const [filter, setFilter] = useState<PlayFilter>("scoring");
  const plays = filter === "scoring" ? detail.scoringPlays : detail.plays;
  const playGroups = groupPlaysByHalfInning(plays);

  return (
    <GameSection className={`${MLB_BOARD} h-fit self-start`} data-testid="mlb-final-play-feed">
      <div className="mb-3 flex justify-center">
        <div
          className="flex rounded-full bg-c2 p-0.5"
          role="group"
          aria-label="Play filter"
        >
          <button
            type="button"
            onClick={() => setFilter("scoring")}
            aria-pressed={filter === "scoring"}
            className={`rounded-full px-2 py-1 text-[18px] font-medium transition-colors ${
              filter === "scoring"
                ? "bg-[var(--white)] text-c1"
                : "text-c3 hover:text-c4"
            }`}
          >
            Scoring plays
          </button>
          <button
            type="button"
            onClick={() => setFilter("all")}
            aria-pressed={filter === "all"}
            className={`rounded-full px-2 py-1 text-[18px] font-medium transition-colors ${
              filter === "all"
                ? "bg-[var(--white)] text-c1"
                : "text-c3 hover:text-c4"
            }`}
          >
            All plays
          </button>
        </div>
      </div>

      {plays.length === 0 ? (
        <p className="text-[18px] text-c3">No plays available</p>
      ) : (
        <ul className="space-y-2">
          {playGroups.map((group) => (
            <HalfInningCard key={group.key} detail={detail} group={group} />
          ))}
        </ul>
      )}
    </GameSection>
  );
}
