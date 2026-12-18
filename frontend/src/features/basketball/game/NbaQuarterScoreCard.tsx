import { GameSection } from "@/shared/ui/GameSection";
import type { GameDetail } from "../lib/types";
import { LineScore } from "./stats/LineScore";

export function NbaQuarterScoreCard({ detail }: { detail: GameDetail }) {
  return (
    <GameSection className="!p-3" data-testid="nba-quarter-score-card">
      <LineScore detail={detail} />
    </GameSection>
  );
}
