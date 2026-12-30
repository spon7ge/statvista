import { useState } from "react";
import { mlbTeamLogoUrl } from "@/features/mlb/league/mlbTeamLogos";

export function MlbHeaderTeamLogo({
  teamAbbrev,
}: {
  teamAbbrev: string | null | undefined;
}) {
  const [failed, setFailed] = useState(false);
  const url = teamAbbrev ? mlbTeamLogoUrl(teamAbbrev) : null;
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
