export type PlayerStatsView = "basic" | "advanced";

export function PlayerStatsHeader({
  view,
  onChange,
  centered = false,
  padded = true,
}: {
  view: PlayerStatsView;
  onChange: (view: PlayerStatsView) => void;
  centered?: boolean;
  padded?: boolean;
}) {
  return (
    <div
      className={`flex items-center justify-between gap-2 ${padded ? "px-[13px] py-[9px]" : ""} ${
        centered
          ? "@min-[648px]/game:grid @min-[648px]/game:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]"
          : ""
      }`}
    >
      <h2
        className={`min-w-0 font-[family-name:var(--font-ui)] text-[16px] font-semibold leading-[1.2] tracking-normal text-c3 @max-[359px]/game:text-[14px] @min-[400px]/game:text-[18px] ${
          centered ? "text-center @min-[648px]/game:col-start-2" : ""
        }`}
      >
        Career averages
      </h2>
      <div
        role="group"
        aria-label="Stat view"
        className={`flex shrink-0 rounded-full border border-line bg-c1 p-1 ${
          centered ? "@min-[648px]/game:justify-self-end" : ""
        }`}
      >
        {(["basic", "advanced"] as const).map((id) => (
          <button
            key={id}
            type="button"
            aria-pressed={view === id}
            onClick={() => onChange(id)}
            className={`rounded-full px-2.5 py-1 text-[14px] @max-[359px]/game:px-1.5 font-semibold leading-[1.2] whitespace-nowrap transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4 @min-[400px]/game:px-4 ${
              view === id ? "bg-[var(--white)] text-c1" : "text-c3 hover:text-c4"
            }`}
          >
            {id === "basic" ? "Basic" : "Advanced"}
          </button>
        ))}
      </div>
    </div>
  );
}
