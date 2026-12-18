export function HitCountCell({
  count,
}: {
  count: { hits: number; n: number } | null | undefined;
}) {
  if (!count || count.n < 3) {
    return <span>—</span>;
  }
  return (
    <span className="tabular-nums">
      {count.hits}/{count.n}
    </span>
  );
}
