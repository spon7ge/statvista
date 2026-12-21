import { createContext, useContext, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";

export type OpenPlayer = (
  name: string,
  extra?: {
    stat?: string;
    line?: number | null;
    opponent?: string;
    side?: string;
  },
) => void;

export const OpenPlayerContext = createContext<OpenPlayer>(() => {});

export function playerSlug(name: string): string {
  return name.trim().toLowerCase().replace(/\s+/g, "-");
}

export function OpenPlayerProvider({ children }: { children: ReactNode }) {
  const [params, setParams] = useSearchParams();
  const open: OpenPlayer = (name, extra) => {
    const next = new URLSearchParams(params);
    next.set("player", playerSlug(name));
    if (extra?.stat) next.set("stat", extra.stat);
    if (extra?.line != null) next.set("line", String(extra.line));
    if (extra?.opponent) next.set("opp", extra.opponent);
    if (extra?.side) next.set("side", extra.side);
    setParams(next);
  };
  return <OpenPlayerContext.Provider value={open}>{children}</OpenPlayerContext.Provider>;
}

export function PlayerNameButton({
  name,
  extra,
  testId,
}: {
  name: string;
  extra?: Parameters<OpenPlayer>[1];
  testId?: string;
}) {
  const open = useContext(OpenPlayerContext);
  return (
    <button
      type="button"
      data-testid={testId}
      className="truncate text-left font-medium text-c3"
      onClick={() => open(name, extra)}
    >
      {name}
    </button>
  );
}
