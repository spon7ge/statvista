import statvistaLogo from "@/assets/statvista-logo-horizontal.svg";

type StatvistaWordmarkProps = {
  className?: string;
};

/** Sidebar lockup: peak mark on the left, statvista word on the right. */
export function StatvistaWordmark({ className = "" }: StatvistaWordmarkProps) {
  return (
    <img
      data-testid="statvista-mark"
      src={statvistaLogo}
      alt="statvista"
      width={200}
      height={39}
      className={`wordmark-mark ${className}`.trim()}
    />
  );
}
