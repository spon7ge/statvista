import { NflLiveCenter } from "./NflLiveCenter";
import type { NflGameDetail } from "./types";

export function NflFinalCenter({ detail }: { detail: NflGameDetail }) {
  return (
    <NflLiveCenter detail={detail} showField={false} />
  );
}
