import type { ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import type { GameStatus } from "../../lib/types";

export type GameTab = { id: string; label: string };

type TabTeams = { away: string; home: string };

/** Props stays off until that tab exists. Players replaces the Away/Home preview tabs. */
export function tabsForGame(status: GameStatus, _teams: TabTeams): GameTab[] {
  if (status === "scheduled") {
    return [
      { id: "preview", label: "Preview" },
      { id: "props", label: "Props" },
      { id: "players", label: "Players" },
    ];
  }
  if (status === "final") {
    return [
      { id: "box", label: "Box" },
      { id: "summary", label: "Summary" },
      { id: "props", label: "Props" },
      { id: "players", label: "Players" },
    ];
  }
  return [
    { id: "summary", label: "Summary" },
    { id: "box", label: "Box" },
    { id: "props", label: "Props" },
  ];
}

export function useGameTab(status: GameStatus, teams: TabTeams) {
  const tabs = tabsForGame(status, teams);
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab");
  const team = params.get("team");
  const fromTeam =
    team && tabs.some((tab) => tab.id === team) ? team : null;
  const active =
    requested && tabs.some((tab) => tab.id === requested)
      ? requested
      : fromTeam ?? tabs[0]?.id ?? "";

  function select(id: string) {
    const next = new URLSearchParams(params);
    next.set("tab", id);
    if (id === "away" || id === "home") {
      next.set("team", id);
    }
    setParams(next, { replace: true });
  }

  return {
    tabs,
    active,
    select,
    player: params.get("player"),
  };
}

export function GameTabs({
  tabs,
  active,
  onSelect,
  idPrefix,
  children,
}: {
  tabs: GameTab[];
  active: string;
  onSelect: (id: string) => void;
  idPrefix: string;
  children: (active: string) => ReactNode;
}) {
  return (
    <div className="space-y-4">
      <div
        role="tablist"
        aria-label="Game details"
        className="flex items-center justify-center gap-1 border-b border-line"
      >
        {tabs.map((tab) => (
          <button
            key={tab.id}
            id={`${idPrefix}${tab.id}-tab`}
            type="button"
            role="tab"
            aria-selected={active === tab.id}
            aria-controls={`${idPrefix}${tab.id}-panel`}
            className={`border-b-2 px-5 py-2 text-sm font-medium transition-colors ${
              active === tab.id
                ? "border-c4 text-c3"
                : "border-transparent text-c3 hover:text-c3"
            }`}
            onClick={() => onSelect(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div
        id={`${idPrefix}${active}-panel`}
        role="tabpanel"
        aria-labelledby={`${idPrefix}${active}-tab`}
      >
        {children(active)}
      </div>
    </div>
  );
}
