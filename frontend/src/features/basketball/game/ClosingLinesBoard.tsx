import type { ReactNode } from "react";
import pinnacleWordmark from "@/assets/pinnacle-wordmark.svg";
import { GameSection } from "@/shared/ui/GameSection";
import { OddsBookmakerLabel } from "@/shared/ui/OddsBookmakerLabel";
import type { LineTrackerModel } from "../lib/nbaLineTracker";

function ClosingBookMark({
  sportsbook,
  label,
}: {
  sportsbook: string;
  label: string;
}) {
  if (sportsbook.trim().toLowerCase() === "pinnacle") {
    return (
      <img
        src={pinnacleWordmark}
        alt="Pinnacle Sports"
        className="h-[18px] w-auto"
      />
    );
  }
  return <OddsBookmakerLabel sportsbook={sportsbook} label={label} />;
}

function SpreadBar({
  tick,
  dot,
  clamp,
  ariaLabel,
}: {
  tick: number;
  dot: number | null;
  clamp: number;
  ariaLabel: string;
}) {
  const toPct = (value: number) => ((value + clamp) / (clamp * 2)) * 100;
  const center = 50;
  const tickPct = toPct(Math.min(Math.max(tick, -clamp), clamp));
  const dotPct = dot == null ? null : toPct(dot);
  const fillLeft = dotPct == null ? center : Math.min(center, dotPct);
  const fillWidth = dotPct == null ? 0 : Math.abs(dotPct - center);

  return (
    <div
      role="img"
      aria-label={ariaLabel}
      className="relative mt-2 h-2 rounded-full bg-c1"
    >
      {dotPct != null ? (
        <span
          className="absolute top-0 h-2 bg-c4"
          style={{ left: `${fillLeft}%`, width: `${fillWidth}%` }}
        />
      ) : null}
      <span
        className="absolute top-[-3px] h-3.5 w-px bg-c3"
        style={{ left: `${tickPct}%` }}
      />
      {dotPct != null ? (
        <span
          className="absolute top-[-3px] size-3.5 -translate-x-1/2 rounded-full bg-c3"
          style={{ left: `${dotPct}%` }}
        />
      ) : null}
    </div>
  );
}

function TotalBar({
  scored,
  pace,
  line,
  scale,
  ariaLabel,
}: {
  scored: number | null;
  pace: number | null;
  line: number;
  scale: number;
  ariaLabel: string;
}) {
  const scoredPct = scored == null ? 0 : Math.min((scored / scale) * 100, 100);
  const pacePct =
    pace == null ? scoredPct : Math.min((pace / scale) * 100, 100);
  const tickPct = Math.min((line / scale) * 100, 100);

  return (
    <div
      role="img"
      aria-label={ariaLabel}
      className="relative mt-2 h-2 rounded-full bg-c1"
    >
      {pace != null && pace > (scored ?? 0) ? (
        <span
          className="absolute top-0 h-2 rounded-full opacity-70"
          style={{
            width: `${pacePct}%`,
            backgroundImage:
              "repeating-linear-gradient(90deg, var(--c4) 0 4px, transparent 4px 8px)",
          }}
        />
      ) : null}
      <span
        className="absolute top-0 h-2 rounded-full bg-c4"
        style={{ width: `${scoredPct}%` }}
      />
      <span
        className="absolute top-[-3px] h-3.5 w-px bg-c3"
        style={{ left: `${tickPct}%` }}
      />
    </div>
  );
}

function MarketTile({
  kicker,
  line,
  status,
  children,
}: {
  kicker: string;
  line: string;
  status: string | null;
  children?: ReactNode;
}) {
  return (
    <div className="min-w-0 border-t border-line px-[13px] py-3 @[560px]:border-l @[560px]:first:border-l-0">
      <p className="text-[12px] text-muted">{kicker}</p>
      <p className="text-[18px] font-semibold text-c3">{line}</p>
      {status ? (
        <p className="mt-2 inline-block rounded-full bg-c4 px-2.5 py-0.5 text-[14px] font-semibold text-c1">
          {status}
        </p>
      ) : null}
      {children}
    </div>
  );
}

export function ClosingLinesBoard({
  testId,
  boardClass,
  pending,
  model,
  sportsbook,
  bookLabel,
  scoresKnown,
  spreadClamp,
  compareCount,
  compareOpen,
  onToggleCompare,
  compareTable,
}: {
  testId: string;
  boardClass: string;
  pending: boolean;
  model: LineTrackerModel | null;
  sportsbook: string | null;
  bookLabel: string | null;
  scoresKnown: boolean;
  spreadClamp: number;
  compareCount: number;
  compareOpen: boolean;
  onToggleCompare: () => void;
  compareTable: ReactNode;
}) {
  return (
    <GameSection data-testid={testId} className={`${boardClass} @container`}>
      <header className="flex items-center justify-between gap-3 px-[13px] py-[9px]">
        <h2 className="font-semibold text-c3">Closing lines</h2>
        {sportsbook && bookLabel ? (
          <ClosingBookMark sportsbook={sportsbook} label={bookLabel} />
        ) : null}
      </header>
      {pending ? (
        <p className="px-[13px] pb-[9px] text-[18px] text-c3">Loading odds…</p>
      ) : !model ? (
        <p className="px-[13px] pb-[9px] text-[18px] text-c3">
          Closing lines unavailable
        </p>
      ) : (
        <>
          <div className="grid grid-cols-1 @[560px]:grid-cols-3">
            {model.spread ? (
              <MarketTile
                kicker="Spread"
                line={model.spread.left}
                status={model.spread.right}
              >
                {scoresKnown ? (
                  <SpreadBar
                    tick={model.spread.tick}
                    dot={model.spread.dot}
                    clamp={spreadClamp}
                    ariaLabel={model.spread.ariaLabel}
                  />
                ) : null}
              </MarketTile>
            ) : null}
            {model.total ? (
              <MarketTile
                kicker="Total"
                line={model.total.left}
                status={model.total.right}
              >
                {scoresKnown ? (
                  <>
                    <TotalBar
                      scored={model.total.scored}
                      pace={model.total.pace}
                      line={model.total.line}
                      scale={model.total.scale}
                      ariaLabel={model.total.ariaLabel}
                    />
                    {model.total.scoredLabel ? (
                      <p className="mt-1.5 text-[14px] text-c3">
                        {model.total.scoredLabel}
                      </p>
                    ) : null}
                    {model.total.moreToGo ? (
                      <p className="text-[14px] text-c3">{model.total.moreToGo}</p>
                    ) : null}
                  </>
                ) : null}
              </MarketTile>
            ) : null}
            {model.money ? (
              <MarketTile
                kicker="Money"
                line={model.money.left}
                status={model.money.right}
              >
                {model.money.underdog ? (
                  <p className="mt-1.5 text-[14px] text-c3">
                    {model.money.underdog}
                  </p>
                ) : null}
              </MarketTile>
            ) : null}
          </div>
          {compareCount > 1 ? (
            <div className="px-[13px] pb-[9px]">
              <button
                type="button"
                aria-expanded={compareOpen}
                className="mt-1 w-full rounded-[16px] border border-line px-3 py-2 text-sm font-medium text-c3"
                onClick={onToggleCompare}
              >
                Compare {compareCount} books
              </button>
              {compareOpen ? compareTable : null}
            </div>
          ) : null}
        </>
      )}
    </GameSection>
  );
}
