import { NflLiveCenter } from "./NflLiveCenter";
import type { NflGameDetail } from "./types";

export function NflFinalCenter({ detail }: { detail: NflGameDetail }) {
  return (
    <NflLiveCenter detail={detail} testId="nfl-final-center" showField={false} />
  );
}
