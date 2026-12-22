import type { ReactNode } from "react";

/** Games pages sit in the shared chrome column; the 300px rail lives on HomeChromeLayout. */
export function GamesPageFrame({ children }: { children: ReactNode }) {
  return children;
}
