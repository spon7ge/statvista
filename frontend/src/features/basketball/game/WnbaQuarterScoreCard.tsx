import { GameSection } from "@/shared/ui/GameSection";
import { NBA_BOARD_FLUSH } from "./nbaGameLayout";
import type { GameDetail } from "../lib/types";
import { LineScore } from "./stats/LineScore";

export function WnbaQuarterScoreCard({ detail }: { detail: GameDetail }) {
  return (
    <GameSection className={NBA_BOARD_FLUSH} data-testid="wnba-quarter-score-card">
      <div className="px-[13px] py-[9px]">
        <LineScore detail={detail} />
      </div>
    </GameSection>
  );
}
