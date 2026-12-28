import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import type { GameDetail, GameDetailHotStreakPlayer } from "../lib/types";
import { NBA_BOARD_FLUSH } from "./nbaGameLayout";
import { PlayerNameText } from "./stats/openPlayer";

function FlameIcon() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill="currentColor"
    >
      <path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z" />
    </svg>
  );
}

function playerInitial(name: string): string {
  const parts = name.trim().split(/\s+/);
  const last = parts[parts.length - 1] ?? "";
  return (last[0] ?? "?").toUpperCase();
}

function HotStreakPhoto({
  player,
  variant,
}: {
  player: GameDetailHotStreakPlayer;
  variant: "hero" | "cell";
}) {
  const [failed, setFailed] = useState(false);
  const showImg = Boolean(player.headshotUrl) && !failed;
  const initial = playerInitial(player.name);

  if (variant === "hero") {
    return (
      <div
        data-testid={`nba-hot-streak-photo-${player.playerKey}`}
        className="relative h-[120px] w-[120px] shrink-0 -mr-4 @[400px]/hot:h-[148px] @[400px]/hot:w-[148px] @[400px]/hot:-mr-2 @[480px]/hot:mt-[-14px] @[480px]/hot:h-[184px] @[480px]/hot:w-[184px]"
      >
        {showImg ? (
          <img
            src={player.headshotUrl!}
            alt=""
            data-testid={`nba-hot-streak-headshot-${player.playerKey}`}
            className="h-full w-full object-cover object-bottom"
            onError={() => setFailed(true)}
          />
        ) : (
          <span
            data-testid={`nba-hot-streak-headshot-fallback-${player.playerKey}`}
            className="flex h-full w-full items-end justify-center"
          >
            <span className="mb-3 flex h-16 w-16 items-center justify-center rounded-full bg-c1 text-2xl font-semibold text-c3">
              {initial}
            </span>
          </span>
        )}
      </div>
    );
  }

  return (
    <div
      data-testid={`nba-hot-streak-photo-${player.playerKey}`}
      className="h-11 w-11 shrink-0 overflow-hidden rounded-full bg-[#38342a]"
    >
      {showImg ? (
        <img
          src={player.headshotUrl!}
          alt=""
          data-testid={`nba-hot-streak-headshot-${player.playerKey}`}
          className="h-full w-full object-cover object-bottom"
          onError={() => setFailed(true)}
        />
      ) : (
        <span
          data-testid={`nba-hot-streak-headshot-fallback-${player.playerKey}`}
          className="flex h-full w-full items-center justify-center text-[16px] font-semibold text-c3"
        >
          {initial}
        </span>
      )}
    </div>
  );
}

function HeroPlayer({ player }: { player: GameDetailHotStreakPlayer }) {
  return (
    <div className="bg-c5 px-4 pt-[14px] text-c1">
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <div className="flex items-center gap-2">
          <FlameIcon />
          <h2 className="text-[18px] font-semibold">Hot streaks</h2>
        </div>
        <p className="text-[14px] font-medium">Last 5 games vs season average</p>
      </div>
      <div className="mt-3 flex items-end gap-3">
        <div className="min-w-0 flex-1 self-center pb-4 text-left">
          <p className="text-[20px] font-semibold leading-[1.15] @[400px]/hot:text-[22px] @[480px]/hot:text-[24px]">
            <PlayerNameText
              name={player.name}
              fullName={player.name}
              className="font-semibold text-c1"
              hoverClassName="hover:underline hover:text-c1"
              focusClassName="focus-visible:outline-c1"
            />{" "}
            <span className="text-[15px] font-medium">{player.teamAbbrev}</span>
          </p>
          <p className="mt-2 flex flex-wrap items-baseline gap-x-2">
            <span className="text-[60px] font-semibold leading-none tracking-[-0.03em] tabular-nums @[400px]/hot:text-[64px] @[480px]/hot:text-[84px]">
              {player.last5Avg}
            </span>
            <span className="text-[18px] font-semibold">{player.label}</span>
          </p>
          <p className="mt-2 text-[16px] font-medium">
            {player.diff} above the usual {player.seasonAvg}
          </p>
        </div>
        <HotStreakPhoto player={player} variant="hero" />
      </div>
    </div>
  );
}

function CellPlayer({ player }: { player: GameDetailHotStreakPlayer }) {
  return (
    <div className="min-w-0 px-[10px] pb-4 pt-[14px] @[400px]/hot:px-4">
      <div className="flex items-start gap-[10px]">
        <HotStreakPhoto player={player} variant="cell" />
        <div className="min-w-0">
          <p className="text-[16px] font-semibold leading-[1.2] text-c3">
            <PlayerNameText
              name={player.name}
              fullName={player.name}
              className="font-semibold text-c3"
            />
          </p>
          <p className="text-[14px] text-c3">{player.teamAbbrev}</p>
        </div>
      </div>
      <p className="mt-[10px] flex flex-wrap items-baseline gap-x-2">
        <span className="text-[44px] font-semibold leading-none tabular-nums text-c5">
          {player.last5Avg}
        </span>
        <span className="text-[16px] font-semibold text-c3">{player.label}</span>
      </p>
      <p className="mt-1 text-[14px] tracking-tight text-[#bdb6a6]">
        {player.diff} above the usual {player.seasonAvg}
      </p>
    </div>
  );
}

export function NbaHotStreaks({ detail }: { detail: GameDetail }) {
  const players = detail.hotStreaks?.players ?? [];
  if (!players.length) return null;
  const [hero, ...rest] = players;

  return (
    <GameSection
      data-testid="nba-hot-streaks"
      className={`w-full ${NBA_BOARD_FLUSH}`}
    >
      <div className="@container/hot">
        <HeroPlayer player={hero!} />
        {rest.length ? (
          <div
            className={`grid bg-c2 ${rest.length === 2 ? "grid-cols-2" : "grid-cols-1"}`}
          >
            {rest.map((player, index) => (
              <div
                key={player.playerKey}
                data-testid={`nba-hot-streak-cell-${index + 2}`}
                className={index === 1 ? "border-l border-line" : undefined}
              >
                <CellPlayer player={player} />
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </GameSection>
  );
}
