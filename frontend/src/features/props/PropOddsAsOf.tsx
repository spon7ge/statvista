const TIME_ZONE = "America/Los_Angeles";

function dayKey(date: Date): string {
  return date.toLocaleDateString("en-US", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "numeric",
    day: "numeric",
  });
}

export function PropOddsAsOf({ asOf }: { asOf?: string | null }) {
  if (!asOf) return null;
  const date = new Date(asOf);
  if (Number.isNaN(date.getTime())) return null;

  const time = date.toLocaleTimeString("en-US", {
    timeZone: TIME_ZONE,
    hour: "numeric",
    minute: "2-digit",
  });
  const formatted =
    dayKey(date) === dayKey(new Date())
      ? time
      : `${date.toLocaleDateString("en-US", {
          timeZone: TIME_ZONE,
          month: "short",
          day: "numeric",
        })}, ${time}`;

  return (
    <p className="text-right text-xs text-muted">
      Odds as of {formatted}
    </p>
  );
}
