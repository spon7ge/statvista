import { useState } from "react";
import { useMlbLineupMatchup } from "@/features/mlb/hooks/useMlbLineupMatchup";
import { useMlbLineups } from "@/features/mlb/hooks/useMlbLineups";
import { useMlbGameLines } from "@/features/mlb/hooks/useMlbGameLines";
import { useMlbOdds } from "@/features/mlb/hooks/useMlbOdds";
import { useMlbTeamPreview } from "@/features/mlb/hooks/useMlbTeamPreview";
import type { ApiMlbLineupGame, ApiMlbLineupSide } from "@/shared/lib/api";
import {
  MlbPregameBroadcastHeader,
  type PregameTab,
} from "./MlbPregameBroadcastHeader";
import { MlbProjectedLineups } from "./MlbProjectedLineups";
import { MlbTeamPreview } from "./MlbTeamPreview";
import { collectMlbOddsBookBoards } from "../lib/mlbOddsBoard";
import type { MlbGameDetailView } from "../lib/types";
import { MLB_GAME_WRAP, MLB_STACK } from "./mlbGameLayout";

function sideComplete(side: ApiMlbLineupSide | undefined | null): boolean {
  return Boolean(side?.pitcher?.name) && side?.batters?.length === 9;
}

/**
 * Matches a lineup slate entry to the current game detail. Requires an
 * exact (case-insensitive) abbrev match on both sides, plus both sides
 * having a confirmed starter and full 9-batter order, so we never show a
 * partially-projected lineup as if it were final.
 *
 * Note: returns the first complete match, so a doubleheader (same two
 * abbrevs twice in one slate) can't be disambiguated by abbrev alone.
 */
function findCompleteMatch(
  games: ApiMlbLineupGame[] | undefined,
  awayAbbrev: string,
  homeAbbrev: string,
): ApiMlbLineupGame | null {
  if (!games) return null;
  const away = awayAbbrev.toUpperCase();
  const home = homeAbbrev.toUpperCase();
  return (
    games.find(
      (game) =>
        game.away_abbrev.toUpperCase() === away &&
        game.home_abbrev.toUpperCase() === home &&
        sideComplete(game.away) &&
        sideComplete(game.home),
    ) ?? null
  );
}

export function MlbPregameCenter({ detail }: { detail: MlbGameDetailView }) {
  const [activeTab, setActiveTab] = useState<PregameTab>("preview");

  const { data, isPending } = useMlbLineups(
    activeTab === "preview" ? detail.gameDate : undefined,
  );
  const oddsQuery = useMlbOdds({ enabled: activeTab === "preview" });
  const linesQuery = useMlbGameLines(detail);
  const matchedGame = findCompleteMatch(
    data?.games,
    detail.away.abbrev,
    detail.home.abbrev,
  );
  const matchupQuery = useMlbLineupMatchup({
    dateEt: detail.gameDate,
    away: detail.away.abbrev,
    home: detail.home.abbrev,
    enabled: activeTab === "preview" && matchedGame !== null,
  });
  const oddsBoards = collectMlbOddsBookBoards(
    oddsQuery.data,
    detail.away.abbrev,
    detail.home.abbrev,
    detail.gameDate ?? undefined,
  );

  const awayPreview = useMlbTeamPreview({
    gamePk: detail.mlbGamePk,
    side: "away",
    enabled: activeTab === "away",
  });
  const homePreview = useMlbTeamPreview({
    gamePk: detail.mlbGamePk,
    side: "home",
    enabled: activeTab === "home",
  });
  const teamPreviewQuery = activeTab === "home" ? homePreview : awayPreview;

  return (
    <div data-testid="mlb-pregame-center" className={MLB_GAME_WRAP}>
      <MlbPregameBroadcastHeader
        detail={detail}
        activeTab={activeTab}
        onTabChange={setActiveTab}
      />
      <div
        id={`mlb-pregame-${activeTab}-panel`}
        role="tabpanel"
        aria-labelledby={`mlb-pregame-${activeTab}-tab`}
        className={
          activeTab === "away" || activeTab === "home" ? MLB_STACK : undefined
        }
      >
        {activeTab === "preview" ? (
          <MlbProjectedLineups
            detail={detail}
            game={matchedGame}
            matchup={matchupQuery.data ?? null}
            isPending={isPending}
            oddsBoards={oddsBoards}
            oddsPending={oddsQuery.isPending}
            oddsLines={linesQuery.data?.books ?? null}
          />
        ) : activeTab === "away" || activeTab === "home" ? (
          <MlbTeamPreview
            data={teamPreviewQuery.data ?? null}
            isPending={teamPreviewQuery.isPending}
            error={
              teamPreviewQuery.isError ? "Failed to load team preview" : null
            }
          />
        ) : null}
      </div>
    </div>
  );
}
