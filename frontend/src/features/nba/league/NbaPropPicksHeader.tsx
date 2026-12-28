import { type ReactNode } from "react";
import { CHROME_STICKY_HEAD, CHROME_TITLE_TOP } from "@/app/layouts/chrome";
import { PropOddsAsOf } from "@/features/props/PropOddsAsOf";
import { PropPicksLeagueSwitcher } from "@/features/home/PropPicksLeagueSwitcher";

export type NbaPropAppTab = "prizepicks" | "underdog";

/** DFS app tab ids shared with prop helpers; research board no longer reads `?app=`. */
export function appFromSearch(value: string | null): NbaPropAppTab {
  return value === "underdog" ? "underdog" : "prizepicks";
}

type NbaPropPicksHeaderProps = {
  oddsAsOf?: string | null;
  children?: ReactNode;
};

export function NbaPropPicksHeader({ children, oddsAsOf }: NbaPropPicksHeaderProps) {
  return (
    <div
      data-testid="nba-prop-picks-header"
      className={`flex flex-col gap-4 ${CHROME_STICKY_HEAD} ${CHROME_TITLE_TOP}`}
    >
      <div className="chrome-title-row">
        <h1 className="chrome-title">Props</h1>
        <PropOddsAsOf asOf={oddsAsOf} />
      </div>
      <PropPicksLeagueSwitcher />
      {children ? (
        <div className="flex flex-wrap items-center gap-2">{children}</div>
      ) : null}
    </div>
  );
}
