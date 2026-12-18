import { type ReactNode, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { MatchupsHeader } from "@/features/basketball/league/MatchupsHeader";
import {
  MatchupsDateNav,
  MatchupsPanel,
} from "@/features/basketball/league/MatchupsPanel";
import {
  isValidEtDate,
  parseMatchupDateParam,
  shiftEtDate,
  slateEtDate,
} from "@/shared/lib/matchupSlateDate";
import type { LeagueSlug } from "@/features/basketball/league/types";
import { mapToMatchupGames } from "@/shared/lib/mapScoreboard";
import { useMlbScoreboard } from "@/features/mlb/hooks/useMlbScoreboard";
import { useNbaScoreboard } from "@/features/basketball/hooks/useNbaScoreboard";
import { useWnbaScoreboard } from "@/features/basketball/hooks/useWnbaScoreboard";

type LeagueMatchupsPageProps = {
  league: LeagueSlug;
};

function MatchupsShell({
  children,
  dateNav,
}: {
  children: ReactNode;
  dateNav?: ReactNode;
}) {
  return (
    <GamesPageFrame>
      <section
        className={`w-full space-y-6 pb-16 sm:pb-20 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`}
      >
        <MatchupsHeader dateNav={dateNav} />
        {children}
      </section>
    </GamesPageFrame>
  );
}

export function LeagueMatchupsPage({ league }: LeagueMatchupsPageProps) {
  if (league === "wnba") {
    return <WnbaMatchupsPage />;
  }

  if (league === "mlb") {
    return <MlbMatchupsPage />;
  }

  if (league === "nba") {
    return <NbaMatchupsPage />;
  }

  return null;
}

function WnbaMatchupsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const today = slateEtDate();
  const raw = searchParams.get("date");
  const selectedDate = parseMatchupDateParam(raw, today);

  useEffect(() => {
    if (raw !== null && !isValidEtDate(raw)) {
      setSearchParams({}, { replace: true });
    }
  }, [raw, setSearchParams]);

  const { games, isLoading, hasNeverLoaded } = useWnbaScoreboard(selectedDate);
  const matchupGames = mapToMatchupGames(games);

  const setDate = (next: string) => {
    if (next === today) setSearchParams({});
    else setSearchParams({ date: next });
  };

  return (
    <MatchupsShell
      dateNav={
        <MatchupsDateNav
          selectedDate={selectedDate}
          todayDate={today}
          onPrevDay={() => setDate(shiftEtDate(selectedDate, -1))}
          onNextDay={() => setDate(shiftEtDate(selectedDate, 1))}
          onGoToday={() => setDate(today)}
        />
      }
    >
      <MatchupsPanel
        games={matchupGames}
        isLoading={isLoading}
        isError={hasNeverLoaded}
      />
    </MatchupsShell>
  );
}

function NbaMatchupsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const today = slateEtDate();
  const raw = searchParams.get("date");
  const selectedDate = parseMatchupDateParam(raw, today);

  useEffect(() => {
    if (raw !== null && !isValidEtDate(raw)) {
      setSearchParams({}, { replace: true });
    }
  }, [raw, setSearchParams]);

  const { games, isLoading, hasNeverLoaded } = useNbaScoreboard(selectedDate);
  const matchupGames = mapToMatchupGames(games);

  const setDate = (next: string) => {
    if (next === today) setSearchParams({});
    else setSearchParams({ date: next });
  };

  return (
    <MatchupsShell
      dateNav={
        <MatchupsDateNav
          selectedDate={selectedDate}
          todayDate={today}
          onPrevDay={() => setDate(shiftEtDate(selectedDate, -1))}
          onNextDay={() => setDate(shiftEtDate(selectedDate, 1))}
          onGoToday={() => setDate(today)}
        />
      }
    >
      <MatchupsPanel
        games={matchupGames}
        isLoading={isLoading}
        isError={hasNeverLoaded}
      />
    </MatchupsShell>
  );
}

function MlbMatchupsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const today = slateEtDate();
  const raw = searchParams.get("date");
  const selectedDate = parseMatchupDateParam(raw, today);

  useEffect(() => {
    if (raw !== null && !isValidEtDate(raw)) {
      setSearchParams({}, { replace: true });
    }
  }, [raw, setSearchParams]);

  const { games, isLoading, hasNeverLoaded } = useMlbScoreboard(selectedDate);
  const matchupGames = mapToMatchupGames(games);

  const setDate = (next: string) => {
    if (next === today) setSearchParams({});
    else setSearchParams({ date: next });
  };

  return (
    <MatchupsShell
      dateNav={
        <MatchupsDateNav
          selectedDate={selectedDate}
          todayDate={today}
          onPrevDay={() => setDate(shiftEtDate(selectedDate, -1))}
          onNextDay={() => setDate(shiftEtDate(selectedDate, 1))}
          onGoToday={() => setDate(today)}
        />
      }
    >
      <MatchupsPanel
        games={matchupGames}
        isLoading={isLoading}
        isError={hasNeverLoaded}
      />
    </MatchupsShell>
  );
}
