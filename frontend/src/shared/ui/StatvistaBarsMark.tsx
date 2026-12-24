type StatvistaBarsMarkProps = {
  className?: string;
};

/** Brand mark: peak line chart, same idea as the sidebar lockup. */
export function StatvistaBarsMark({
  className = "size-4",
}: StatvistaBarsMarkProps) {
  return (
    <svg
      className={`shrink-0 ${className}`}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      data-testid="statvista-bars-mark"
    >
      <polyline points="3.5,17.5 9,8.5 12.5,13 17.5,4.5 21,16" />
      <circle cx="17.5" cy="4.5" r="1.9" fill="currentColor" stroke="none" />
    </svg>
  );
}
