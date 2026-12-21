type BarGame = { value: number | null; low_min?: boolean };

export function FormBars({
  games,
  line,
  side = "over",
}: {
  games: BarGame[];
  line: number;
  side?: "over" | "under";
}) {
  const ordered = [...games].reverse();
  // Cover margins can be negative. Scale by magnitude so a loss still paints
  // a non-negative bar; hit/miss stays based on the signed value.
  const peak = Math.max(
    Math.abs(line),
    ...ordered.map((game) => Math.abs(game.value ?? 0)),
    1,
  );
  const width = 120;
  const height = 36;
  const gap = 2;
  const barWidth = ordered.length
    ? (width - gap * (ordered.length - 1)) / ordered.length
    : width;
  const lineY = height - (Math.abs(line) / peak) * height;

  return (
    <svg
      data-testid="form-bars"
      viewBox={`0 0 ${width} ${height}`}
      className="h-9 w-full"
      role="img"
      aria-label="Last ten games"
    >
      {ordered.map((game, index) => {
        const value = game.value ?? 0;
        const barHeight = (Math.abs(value) / peak) * height;
        const hit =
          game.value != null &&
          (side === "under" ? game.value < line : game.value > line);
        return (
          <rect
            key={`${index}-${game.value}`}
            data-hit={hit ? "yes" : "no"}
            x={index * (barWidth + gap)}
            y={height - barHeight}
            width={barWidth}
            height={barHeight}
            fill={hit ? "var(--c4)" : "color-mix(in srgb, var(--c3) 35%, transparent)"}
            opacity={game.low_min ? 0.45 : 1}
          />
        );
      })}
      <line
        x1={0}
        x2={width}
        y1={lineY}
        y2={lineY}
        stroke="var(--c5)"
        strokeWidth={1}
      />
    </svg>
  );
}
