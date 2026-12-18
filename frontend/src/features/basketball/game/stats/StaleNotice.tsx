export function StaleNotice({
  stale,
  missing,
  throughDate,
}: {
  stale: boolean;
  missing: boolean;
  throughDate: string | null;
}) {
  if (!stale && !missing) {
    return throughDate ? (
      <p className="text-[13px] text-c3">Stats through {throughDate}</p>
    ) : null;
  }
  return (
    <p data-testid="players-stale-notice" className="text-[13px] text-c3">
      {missing
        ? "Season logs have not been written yet."
        : "Season logs are more than 36 hours old."}
      {throughDate ? ` Stats through ${throughDate}.` : ""}
    </p>
  );
}
