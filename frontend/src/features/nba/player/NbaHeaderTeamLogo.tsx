import { useState } from "react";
import { nbaTeamLogoUrl } from "@/features/nba/league/nbaTeamLogos";

/** ESPN profile abbrevs that differ from the logo table's tricodes. */
const LOGO_ABBREV: Record<string, string> = {
  GS: "GSW",
  NO: "NOP",
  NY: "NYK",
  PHO: "PHX",
  SA: "SAS",
  UTAH: "UTA",
  WSH: "WAS",
};

export function NbaHeaderTeamLogo({
  teamAbbrev,
}: {
  teamAbbrev: string | null | undefined;
}) {
  const [failed, setFailed] = useState(false);
  const key = teamAbbrev?.trim().toUpperCase() ?? "";
  const url = key ? nbaTeamLogoUrl(LOGO_ABBREV[key] ?? key) : null;
  if (!url || failed) return null;
  return (
    <img
      src={url}
      alt=""
      aria-hidden="true"
      className="pointer-events-none absolute top-1/2 left-1/2 z-0 h-[260px] w-[260px] max-w-none -translate-x-1/2 -translate-y-1/2 object-contain opacity-[0.12]"
      onError={() => setFailed(true)}
    />
  );
}
