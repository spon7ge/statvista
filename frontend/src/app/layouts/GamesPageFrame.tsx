import type { ReactNode } from "react";

/**
 * Empty right column on Games pages. Width matches the 300px rail that
 * starts at the md breakpoint; below that the column is hidden.
 */
export function GamesPageFrame({ children }: { children: ReactNode }) {
  return (
    <div className="flex w-full items-start">
      <div className="min-w-0 flex-1">{children}</div>
      <div
        data-right-column=""
        aria-hidden="true"
        className="relative hidden w-[300px] shrink-0 md:block"
      />
    </div>
  );
}
