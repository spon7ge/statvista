import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { FormBars } from "./FormBars";
import { HitCountCell } from "./HitCountCell";

export function PropCard({
  row,
  dimmed,
}: {
  row: ApiNbaPropBoardRow;
  dimmed: boolean;
}) {
  return (
    <article
      data-testid="prop-card"
      className={`rounded bg-c2 p-3 text-[14px] text-c3 ${dimmed ? "opacity-40" : ""}`}
    >
      <p className="font-medium">{row.player_name}</p>
      <p>{row.market_label}</p>
      <p>
        L10 <HitCountCell count={row.hits_l10} />
      </p>
      <FormBars games={row.last10} line={row.line} side={row.side} />
    </article>
  );
}
