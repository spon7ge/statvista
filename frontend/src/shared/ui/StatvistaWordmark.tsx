type StatvistaWordmarkProps = {
  className?: string;
};

/** Sidebar/header lockup: peak line-chart mark + larger statvista word. */
export function StatvistaWordmark({ className = "" }: StatvistaWordmarkProps) {
  return (
    <span
      role="img"
      aria-label="statvista"
      className={`wordmark ${className}`.trim()}
    >
      <svg
        data-testid="statvista-mark"
        viewBox="2 2.5 28 23"
        className="wordmark-mark"
        fill="none"
        aria-hidden
      >
        <polyline
          points="5,23 12,11 16.5,17 23,6 28,21"
          stroke="var(--c3)"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="23" cy="6" r="2.5" fill="var(--c4)" />
      </svg>
      <span className="wordmark-type">statvista</span>
    </span>
  );
}
