import type { ApiNbaPropBoardRow } from "@/shared/lib/api";

export function keyPropRows(rows: ApiNbaPropBoardRow[]): ApiNbaPropBoardRow[] {
  return rows
    .filter((row) => (row.hits_l10?.n ?? 0) >= 5)
    .sort((a, b) => {
      const left = (a.hits_l10?.hits ?? 0) / (a.hits_l10?.n ?? 1);
      const right = (b.hits_l10?.hits ?? 0) / (b.hits_l10?.n ?? 1);
      if (right !== left) return right - left;
      return b.books.length - a.books.length;
    })
    .slice(0, 6);
}

export function KeyPropsCard({ rows }: { rows: ApiNbaPropBoardRow[] }) {
  const picked = keyPropRows(rows);
  if (picked.length === 0) return null;
  return (
    <section data-testid="key-props" className="space-y-1 text-[14px] text-c3">
      <h3 className="font-medium">Key props</h3>
      <ol>
        {picked.map((row) => (
          <li key={`${row.player_key}-${row.stat}-${row.line}`}>
            {row.player_name} {row.market_label}
          </li>
        ))}
      </ol>
    </section>
  );
}
