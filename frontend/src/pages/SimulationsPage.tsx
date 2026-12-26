import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  CHROME_PAGE_X,
  CHROME_STICKY_HEAD,
  CHROME_TITLE_TOP,
} from "@/app/layouts/chrome";
import {
  gamesNbaTeamColor,
  resolveNbaTeamColor,
} from "@/features/basketball/league/nbaTeamColors";
import {
  nbaTeamLogoUrl,
  resolveNbaDisplayLogoUrl,
} from "@/features/nba/league/nbaTeamLogos";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import { bookDisplayName } from "@/features/basketball/lib/wnbaBookLabels";
import { formatAmericanOdds } from "@/features/basketball/lib/wnbaOddsBoard";
import { NBA_BOOK_CHIP_ORDER } from "@/features/nba/league/sortNbaPropBoard";
import {
  fetchNbaGameLines,
  fetchNbaOdds,
  fetchNbaScoreboard,
  fetchNbaScoreboardByDate,
  fetchNbaSimulationBets,
  fetchNbaSimulationGame,
  fetchNbaSimulationReady,
  fetchNbaSimulationSetup,
  postNbaSimulation,
  type ApiNbaOddsGame,
  type ApiSimulationBets,
  type ApiSimulationGame,
  type ApiSimulationPlayer,
  type ApiSimulationRun,
  type ApiSimulationSetup,
  type NbaScoreboardResponse,
} from "@/shared/lib/api";
import { shiftEtDate, slateEtDate } from "@/shared/lib/matchupSlateDate";
import { IconChevron } from "@/shared/ui/Icons";
import { OddsBookmakerLabel } from "@/shared/ui/OddsBookmakerLabel";
import { TeamAbbrevAvatar } from "@/shared/ui/TeamAbbrevAvatar";

const BOOK_KEY = "statvista.simulations.book";
const WIDE_GAMES_QUERY = "(min-width: 720px)";

function gamesPerRow(): number {
  if (typeof window.matchMedia !== "function") return 4;
  return window.matchMedia(WIDE_GAMES_QUERY).matches ? 4 : 2;
}

function useGamesPerRow(): number {
  const [count, setCount] = useState(gamesPerRow);

  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(WIDE_GAMES_QUERY);
    function sync() {
      setCount(media.matches ? 4 : 2);
    }
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  return count;
}

const MARKET_FILTERS = [
  { id: "all", label: "All" },
  { id: "game", label: "Game lines" },
  { id: "points", label: "Points" },
  { id: "rebounds", label: "Rebounds" },
  { id: "assists", label: "Assists" },
  { id: "threes", label: "Threes" },
  { id: "combos", label: "Combos" },
] as const;
const COMBO_STATS = ["pts_rebs", "pts_asts", "rebs_asts", "pts_rebs_asts"];
const BETS_SHOWN = 8;

type RunRequest = {
  minutes: Record<string, number>;
  score: { home_margin: number; total: number } | null;
};

const DEFAULT_REQUEST: RunRequest = { minutes: {}, score: null };

type UpcomingTeam = {
  abbrev: string;
  name: string;
  logoUrl: string | null;
};

type UpcomingGame = {
  id: string;
  start: string;
  away: UpcomingTeam;
  home: UpcomingTeam;
  date: string;
  spread: string | null;
};

/** ESPN scoreboard tricodes that differ from the logo table. */
const ESPN_LOGO_ABBREV: Record<string, string> = {
  GS: "GSW",
  NO: "NOP",
  NY: "NYK",
  PHO: "PHX",
  SA: "SAS",
  UTAH: "UTA",
  WSH: "WAS",
};

function simulationTeamLogoUrl(
  abbrev: string,
  logoUrl: string | null | undefined,
): string | null {
  const fromFeed = resolveNbaDisplayLogoUrl(abbrev, logoUrl ?? null);
  if (fromFeed) return fromFeed;
  const key = abbrev.trim().toUpperCase();
  return nbaTeamLogoUrl(ESPN_LOGO_ABBREV[key] ?? key);
}

function rememberedBook(): string {
  try {
    return localStorage.getItem(BOOK_KEY) || "draftkings";
  } catch {
    return "draftkings";
  }
}

function formatTip(start: string): string {
  const date = new Date(start);
  if (Number.isNaN(date.getTime())) return start;
  return new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function marketLabel(game: ApiNbaOddsGame | undefined): string | null {
  if (!game) return null;
  const total = game.total;
  if (game.spread_line == null || !game.spread_team_abbrev) {
    return total == null ? null : `total ${total}`;
  }
  const line = game.spread_line > 0 ? `+${game.spread_line}` : `${game.spread_line}`;
  return `${game.spread_team_abbrev} ${line}${total == null ? "" : `, total ${total}`}`;
}

function defaultMinutes(setup: ApiSimulationSetup): Record<string, number> {
  const minutes: Record<string, number> = {};
  for (const player of [...setup.away.players, ...setup.home.players]) {
    minutes[player.key] = player.default_minutes;
  }
  return minutes;
}

function changeCount(
  setup: ApiSimulationSetup,
  minutes: Record<string, number>,
): number {
  let count = 0;
  for (const player of [...setup.away.players, ...setup.home.players]) {
    if (Math.abs((minutes[player.key] ?? 0) - player.default_minutes) > 0.05) {
      count += 1;
    }
  }
  return count;
}

function rescaleTeam(
  players: ApiSimulationPlayer[],
  minutes: Record<string, number>,
  locked: Set<string>,
): Record<string, number> {
  const next = { ...minutes };
  const keys = players.map((player) => player.key);
  const active = keys.filter((key) => (next[key] ?? 0) > 0);
  const lockedSum = active
    .filter((key) => locked.has(key))
    .reduce((sum, key) => sum + (next[key] ?? 0), 0);
  const unlocked = active.filter((key) => !locked.has(key));
  if (!unlocked.length) return next;
  const remaining = Math.max(0, 240 - lockedSum);
  const weights = unlocked.map((key) => Math.max(next[key] ?? 0, 1));
  const weightSum = weights.reduce((sum, value) => sum + value, 0);
  unlocked.forEach((key, index) => {
    next[key] = Math.round(((weights[index] / weightSum) * remaining) * 10) / 10;
  });
  const drift =
    Math.round(
      (240 - keys.reduce((sum, key) => sum + (next[key] ?? 0), 0)) * 10,
    ) / 10;
  const target = unlocked[0];
  if (target) next[target] = Math.round(((next[target] ?? 0) + drift) * 10) / 10;
  return next;
}

function lockedPayload(
  setup: ApiSimulationSetup,
  minutes: Record<string, number>,
  locked: Set<string>,
): Record<string, number> {
  const payload: Record<string, number> = {};
  for (const player of [...setup.away.players, ...setup.home.players]) {
    if (locked.has(player.key)) payload[player.key] = minutes[player.key] ?? 0;
  }
  return payload;
}

/** The API puts the player's name in the bet, and the row already shows it. */
function betLabel(bet: string, playerName: string | null): string {
  if (!playerName || !bet.startsWith(`${playerName} `)) return bet;
  const rest = bet.slice(playerName.length + 1);
  return rest.charAt(0).toUpperCase() + rest.slice(1);
}

function runTime(stamp: string): string {
  const date = new Date(stamp);
  if (Number.isNaN(date.getTime())) return stamp;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function SimulationsPage() {
  const [params, setParams] = useSearchParams();
  const gameId = params.get("game");
  const [games, setGames] = useState<UpcomingGame[]>([]);
  const [gamePageStart, setGamePageStart] = useState(0);
  const [gamesState, setGamesState] = useState<
    "loading" | "ready" | "empty" | "error"
  >("loading");
  const [setup, setSetup] = useState<ApiSimulationSetup | null>(null);
  const [setupError, setSetupError] = useState<string | null>(null);
  const [minutes, setMinutes] = useState<Record<string, number>>({});
  const [locked, setLocked] = useState<Set<string>>(new Set());
  const [lineupsOpen, setLineupsOpen] = useState(false);
  const [scoreOpen, setScoreOpen] = useState(false);
  const [scoreMode, setScoreMode] = useState<"engine" | "user">("engine");
  const [homeMargin, setHomeMargin] = useState(0);
  const [total, setTotal] = useState(220);
  const [showRoster, setShowRoster] = useState(false);
  const [run, setRun] = useState<ApiSimulationRun | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [runSeconds, setRunSeconds] = useState(0);
  // What the results on screen were run with.
  const [runRequest, setRunRequest] = useState<RunRequest>(DEFAULT_REQUEST);
  // Goes up on every game change and run, so a late response can be dropped.
  const runToken = useRef(0);
  const [book, setBook] = useState(rememberedBook);
  const [bets, setBets] = useState<ApiSimulationBets | null>(null);
  const [betsState, setBetsState] = useState<"idle" | "loading" | "ready" | "error">(
    "idle",
  );
  const [market, setMarket] = useState<(typeof MARKET_FILTERS)[number]["id"]>("all");
  const [showAllBets, setShowAllBets] = useState(false);
  const [boxTeam, setBoxTeam] = useState<"away" | "home">("home");
  const [boxMode, setBoxMode] = useState<"average" | "game">("average");
  const [gameIndex, setGameIndex] = useState(0);
  const [oneGame, setOneGame] = useState<ApiSimulationGame | null>(null);
  const gamesPerRowCount = useGamesPerRow();

  useEffect(() => {
    let cancelled = false;
    async function loadGames() {
      try {
        const today = slateEtDate();
        const tomorrow = shiftEtDate(today, 1);
        const [todayBoard, tomorrowBoard, odds] = await Promise.all([
          fetchNbaScoreboard(),
          fetchNbaScoreboardByDate(tomorrow),
          fetchNbaOdds().catch(() => null),
        ]);
        const boards: { date: string; board: NbaScoreboardResponse }[] = [
          { date: todayBoard.date || today, board: todayBoard },
        ];
        if (tomorrowBoard.date !== todayBoard.date) {
          boards.push({
            date: tomorrowBoard.date || tomorrow,
            board: tomorrowBoard,
          });
        }
        const upcoming: UpcomingGame[] = [];
        for (const { date, board } of boards) {
          for (const game of board.games) {
            if (game.status !== "scheduled") continue;
            const id = game.espn_event_id || game.id;
            let oddsGame = (
              odds?.book_boards?.length ? odds.book_boards : odds?.games
            )?.find(
              (row) =>
                row.away_abbrev === game.away.abbrev &&
                row.home_abbrev === game.home.abbrev &&
                (!row.game_date || row.game_date === date),
            );
            if (!oddsGame && date !== today) {
              try {
                const lines = await fetchNbaGameLines({
                  date,
                  away: game.away.abbrev,
                  home: game.home.abbrev,
                });
                const latest = lines.books.find((row) => row.latest)?.latest;
                if (latest) {
                  const homeSpread = latest.home.spread?.line ?? null;
                  oddsGame = {
                    home_abbrev: game.home.abbrev,
                    away_abbrev: game.away.abbrev,
                    spread_team_abbrev:
                      homeSpread == null
                        ? null
                        : homeSpread < 0
                          ? game.home.abbrev
                          : game.away.abbrev,
                    spread_line:
                      homeSpread == null ? null : -Math.abs(homeSpread),
                    total: latest.away.total?.line ?? latest.home.total?.line ?? null,
                    away_moneyline: latest.away.moneyline,
                    home_moneyline: latest.home.moneyline,
                    game_date: date,
                    sportsbook: lines.books[0]?.sportsbook ?? null,
                    board: latest,
                  };
                }
              } catch {
                oddsGame = undefined;
              }
            }
            upcoming.push({
              id,
              start: game.start_time_et,
              away: {
                abbrev: game.away.abbrev,
                name: game.away.name,
                logoUrl: simulationTeamLogoUrl(
                  game.away.abbrev,
                  game.away.logo_url,
                ),
              },
              home: {
                abbrev: game.home.abbrev,
                name: game.home.name,
                logoUrl: simulationTeamLogoUrl(
                  game.home.abbrev,
                  game.home.logo_url,
                ),
              },
              date,
              spread: marketLabel(oddsGame),
            });
          }
        }
        if (!cancelled) {
          setGames(upcoming);
          setGamePageStart(0);
          setGamesState(upcoming.length ? "ready" : "empty");
        }
      } catch {
        if (!cancelled) setGamesState("error");
      }
    }
    void loadGames();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const token = ++runToken.current;
    setSetup(null);
    setSetupError(null);
    setRun(null);
    setRunError(null);
    setRunning(false);
    setBets(null);
    setBetsState("idle");
    if (!gameId) return;
    let cancelled = false;
    fetchNbaSimulationSetup(gameId)
      .then((payload) => {
        if (cancelled) return;
        setSetup(payload);
        setMinutes(defaultMinutes(payload));
        setLocked(new Set());
        setHomeMargin(payload.market_margin ?? 0);
        setTotal(payload.market_total ?? 220);
        setScoreMode("engine");
        setLineupsOpen(false);
        setScoreOpen(false);
        setShowRoster(false);
        setBoxMode("average");
        setGameIndex(0);
        setShowAllBets(false);
        if (payload.books.length && !payload.books.includes(book)) {
          setBook(payload.books[0]);
        }
        if (payload.engine.mode === "off") return;
        fetchNbaSimulationReady(gameId)
          .then((ready) => {
            // Pressing Run first moves the token on, and that run wins.
            if (cancelled || !ready || token !== runToken.current) return;
            setRunRequest(DEFAULT_REQUEST);
            setRun(ready);
          })
          .catch(() => {
            // Nothing is ready, so the Run button is the way in.
          });
      })
      .catch(() => {
        if (!cancelled) setSetupError("Could not load this game.");
      });
    return () => {
      cancelled = true;
    };
  }, [gameId]);

  useEffect(() => {
    if (!run) return;
    let cancelled = false;
    setBets(null);
    setBetsState("loading");
    fetchNbaSimulationBets(run.run_id, book)
      .then((payload) => {
        if (!cancelled) {
          setBets(payload);
          setBetsState("ready");
        }
      })
      .catch(async (error: Error & { status?: number }) => {
        if (error.status === 404 && gameId) {
          try {
            // The run expired. Repeat it as it was, not with later edits.
            const next = await postNbaSimulation(gameId, runRequest);
            if (!cancelled) setRun(next);
            return;
          } catch {
            if (!cancelled) {
              setBets(null);
              setBetsState("error");
            }
            return;
          }
        }
        if (!cancelled) {
          setBets(null);
          setBetsState("error");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [run?.run_id, book]);

  useEffect(() => {
    if (!run || boxMode !== "game") {
      setOneGame(null);
      return;
    }
    let cancelled = false;
    fetchNbaSimulationGame(run.run_id, gameIndex)
      .then((payload) => {
        if (!cancelled) setOneGame(payload);
      })
      .catch(() => {
        if (!cancelled) setOneGame(null);
      });
    return () => {
      cancelled = true;
    };
  }, [run?.run_id, boxMode, gameIndex]);

  useEffect(() => {
    if (!gameId || !games.length) return;
    const selectedIndex = games.findIndex((game) => game.id === gameId);
    if (selectedIndex < 0) return;
    setGamePageStart((start) => {
      if (
        selectedIndex >= start &&
        selectedIndex < start + gamesPerRowCount
      ) {
        return start;
      }
      return Math.floor(selectedIndex / gamesPerRowCount) * gamesPerRowCount;
    });
  }, [gameId, games, gamesPerRowCount]);

  useEffect(() => {
    if (!running) return;
    const started = Date.now();
    setRunSeconds(0);
    const timer = setInterval(
      () => setRunSeconds(Math.floor((Date.now() - started) / 1000)),
      1000,
    );
    return () => clearInterval(timer);
  }, [running]);

  const engineOff = setup?.engine.mode === "off";
  const usesMarket = Boolean(setup?.engine.uses_market_lines);
  const runCount = setup?.engine.runs ?? 10000;
  const oddsMissing =
    usesMarket &&
    setup != null &&
    (setup.market_margin == null || setup.market_total == null) &&
    scoreMode !== "user";
  const changes = setup ? changeCount(setup, minutes) : 0;
  const request: RunRequest = {
    minutes: setup ? lockedPayload(setup, minutes, locked) : {},
    score: scoreMode === "user" ? { home_margin: homeMargin, total } : null,
  };
  const staleResults =
    run != null && JSON.stringify(request) !== JSON.stringify(runRequest);
  const books = (setup?.books ?? []).filter(
    (name) =>
      name !== "underdog" && NBA_BOOK_CHIP_ORDER.includes(name as never),
  );

  function selectGame(id: string) {
    setParams({ game: id });
  }

  function applyTeamMinutes(
    side: "away" | "home",
    nextMinutes: Record<string, number>,
    nextLocked: Set<string>,
  ) {
    if (!setup) return;
    setMinutes(rescaleTeam(setup[side].players, nextMinutes, nextLocked));
    setLocked(nextLocked);
  }

  function updateMinutes(player: ApiSimulationPlayer, side: "away" | "home", next: number) {
    const nextLocked = new Set(locked).add(player.key);
    applyTeamMinutes(
      side,
      { ...minutes, [player.key]: Math.max(0, Math.min(48, next)) },
      nextLocked,
    );
  }

  function togglePlayer(player: ApiSimulationPlayer, side: "away" | "home") {
    const current = minutes[player.key] ?? 0;
    const nextValue = current > 0 ? 0 : Math.max(player.default_minutes, 8);
    updateMinutes(player, side, nextValue);
  }

  function resetSetup() {
    if (!setup) return;
    setMinutes(defaultMinutes(setup));
    setLocked(new Set());
    setScoreMode("engine");
    setHomeMargin(setup.market_margin ?? 0);
    setTotal(setup.market_total ?? 220);
  }

  async function runGames() {
    if (!gameId || !setup || engineOff) return;
    const token = ++runToken.current;
    setRunning(true);
    setRunError(null);
    try {
      const payload = await postNbaSimulation(gameId, request);
      if (token !== runToken.current) return;
      setRunRequest(request);
      setRun(payload);
      setBoxMode("average");
      setGameIndex(0);
    } catch (error) {
      if (token !== runToken.current) return;
      const status = (error as Error & { status?: number }).status;
      if (status === 429) {
        setRunError("The simulation is busy. Try again in a moment.");
      } else if (status === 503) {
        setRunError(
          setup?.engine.mode === "off"
            ? "Coming soon"
            : "Simulations are temporarily unavailable.",
        );
      } else {
        setRunError("The simulation failed. Try again.");
      }
    } finally {
      if (token === runToken.current) setRunning(false);
    }
  }

  const filteredBets = useMemo(() => {
    const rows = bets?.bets ?? [];
    if (market === "all") return rows;
    if (market === "game") return rows.filter((row) => row.kind !== "prop");
    if (market === "combos") {
      return rows.filter((row) => COMBO_STATS.includes(row.stat ?? ""));
    }
    return rows.filter((row) => row.stat === market);
  }, [bets, market]);
  const visibleBets = showAllBets
    ? filteredBets
    : filteredBets.slice(0, BETS_SHOWN);
  const teamRange =
    run && boxTeam === "away"
      ? [run.away_score_p10, run.away_score_p90]
      : [run?.home_score_p10, run?.home_score_p90];

  const boxRows =
    boxMode === "game" && oneGame
      ? oneGame.players.filter((row) => row.team === boxTeam && row.minutes > 0)
      : (run?.box_score.filter((row) => row.team === boxTeam && row.minutes > 0) ??
        []);
  const visibleGames = games.slice(
    gamePageStart,
    gamePageStart + gamesPerRowCount,
  );
  const canPageGamesBack = gamePageStart > 0;
  const canPageGamesForward = gamePageStart + gamesPerRowCount < games.length;

  return (
    <div className="space-y-0 overflow-x-clip pb-8">
      <section className={`max-w-6xl space-y-4 pb-16 sm:pb-20 ${CHROME_PAGE_X}`}>
        <div
          data-testid="simulations-header"
          className={`flex flex-col gap-4 ${CHROME_STICKY_HEAD} ${CHROME_TITLE_TOP}`}
        >
          <div className="chrome-title-row">
            <h1 className="chrome-title">Simulations</h1>
          </div>
        </div>

        {gamesState === "loading" ? <p>Loading upcoming games</p> : null}
        {gamesState === "empty" ? <p>No upcoming games</p> : null}
        {gamesState === "error" ? <p>Upcoming games are unavailable.</p> : null}

        {games.length ? (
          <div className="flex items-center gap-2">
            {canPageGamesBack ? (
              <button
                type="button"
                aria-label="Previous games"
                onClick={() =>
                  setGamePageStart((start) =>
                    Math.max(0, start - gamesPerRowCount),
                  )
                }
                className="icon-btn size-11 shrink-0"
              >
                <IconChevron className="icon-rotate-90" />
              </button>
            ) : null}
            <div
              className={`grid min-w-0 flex-1 gap-3 ${
                gamesPerRowCount === 4 ? "grid-cols-4" : "grid-cols-2"
              }`}
            >
              {visibleGames.map((game) => {
                const selected = game.id === gameId;
                return (
                  <button
                    key={game.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => selectGame(game.id)}
                    className={`flex min-h-11 flex-col gap-1.5 rounded-[16px] border-2 bg-c2 px-3.5 py-3 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4 ${
                      selected ? "border-c4" : "border-c2"
                    }`}
                  >
                    <span className="text-[14px] text-c3/70">{formatTip(game.start)}</span>
                    <span className="flex min-w-0 items-center gap-2 font-semibold">
                      <TeamAbbrevAvatar
                        abbrev={game.away.abbrev}
                        logoUrl={game.away.logoUrl}
                        sizeClassName="size-6"
                      />
                      <span className="min-w-0 truncate">{game.away.name}</span>
                    </span>
                    <span className="flex min-w-0 items-center gap-2 font-semibold">
                      <TeamAbbrevAvatar
                        abbrev={game.home.abbrev}
                        logoUrl={game.home.logoUrl}
                        sizeClassName="size-6"
                      />
                      <span className="min-w-0 truncate">{game.home.name}</span>
                    </span>
                    {game.spread ? (
                      <span className="text-[14px] text-c3/70">{game.spread}</span>
                    ) : null}
                  </button>
                );
              })}
            </div>
            {canPageGamesForward ? (
              <button
                type="button"
                aria-label="More games"
                onClick={() =>
                  setGamePageStart((start) => start + gamesPerRowCount)
                }
                className="icon-btn size-11 shrink-0"
              >
                <IconChevron className="icon-rotate-270" />
              </button>
            ) : null}
          </div>
        ) : null}

        {setupError ? <p>{setupError}</p> : null}
        {gameId && !setup && !setupError ? <p>Loading game</p> : null}

        {setup ? (
          <>
            <section
              aria-label="Set up the simulation"
              className="rounded-[16px] bg-c2 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    aria-expanded={lineupsOpen}
                    onClick={() => setLineupsOpen((open) => !open)}
                    className={`min-h-11 rounded-full border px-4 font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-c4 ${
                      changes ? "border-c4" : "border-c3/30"
                    }`}
                  >
                    {changes ? `Lineups: ${changes} changes` : "Lineups: projected"}
                  </button>
                  {setup.engine.supports_score_target || setup.engine.mode === "off" ? (
                    <button
                      type="button"
                      aria-expanded={scoreOpen}
                      onClick={() => setScoreOpen((open) => !open)}
                      className={`min-h-11 rounded-full border px-4 font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-c4 ${
                        scoreMode === "user" ? "border-c4" : "border-c3/30"
                      }`}
                    >
                      {scoreMode === "user"
                        ? `Score: ${homeMargin < 0 ? setup.away.abbrev : setup.home.abbrev} by ${Math.abs(homeMargin)}, total ${total}`
                        : "Score: engine decides"}
                    </button>
                  ) : null}
                  {changes || scoreMode === "user" ? (
                    <button
                      type="button"
                      onClick={resetSetup}
                      className="min-h-11 px-2.5 font-medium text-c4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-c4"
                    >
                      Reset
                    </button>
                  ) : null}
                </div>
                <button
                  type="button"
                  onClick={() => void runGames()}
                  disabled={engineOff || running || oddsMissing}
                  className="min-h-12 w-full rounded-full bg-c4 px-6 font-semibold text-c1 disabled:opacity-60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4 min-[720px]:w-auto"
                >
                  {engineOff
                    ? "Coming soon"
                    : running
                      ? `Running… ${runSeconds}s`
                      : `Run ${runCount.toLocaleString("en-US")} games`}
                </button>
              </div>
              {oddsMissing ? (
                <p>Odds for this game aren't out yet. Set a score to run it now.</p>
              ) : null}

              {lineupsOpen ? (
                <div className="mt-4 grid gap-8 min-[720px]:grid-cols-2">
                  {(["away", "home"] as const).map((side) => {
                    const team = setup[side];
                    const rows = team.players.filter(
                      (player) =>
                        showRoster ||
                        player.in_rotation ||
                        (minutes[player.key] ?? 0) > 0,
                    );
                    return (
                      <div key={side}>
                        <div className="mb-1.5 flex items-center justify-between font-semibold">
                          <span className="flex min-w-0 items-center gap-2">
                            <TeamAbbrevAvatar
                              abbrev={team.abbrev}
                              logoUrl={simulationTeamLogoUrl(team.abbrev, null)}
                              sizeClassName="size-6"
                            />
                            <span className="truncate">{team.name}</span>
                          </span>
                          <span className="text-[14px] font-normal text-c3/70">
                            Minutes
                          </span>
                        </div>
                        {rows.map((player) => {
                          const value = minutes[player.key] ?? 0;
                          const inn = value > 0;
                          return (
                            <div
                              key={player.key}
                              className="flex min-h-11 items-center gap-2 border-t border-line"
                            >
                              <button
                                type="button"
                                aria-pressed={inn}
                                aria-label={
                                  inn
                                    ? `${player.name} is in, rule out`
                                    : `${player.name} is out, put in`
                                }
                                onClick={() => togglePlayer(player, side)}
                                className={`h-8 w-[52px] shrink-0 rounded-full text-[14px] font-semibold ${
                                  inn
                                    ? "bg-[#12362a] text-[#6fe3b0]"
                                    : "bg-[#5a1a22] text-[#ffb3ba]"
                                }`}
                              >
                                {inn ? "In" : "Out"}
                              </button>
                              <span
                                className={`min-w-0 flex-1 truncate ${
                                  inn ? "" : "text-c3/70"
                                }`}
                              >
                                {player.name}{" "}
                                <span className="text-[14px] text-c3/70">
                                  {player.position}
                                  {player.gtd ? " GTD" : ""}
                                </span>
                              </span>
                              <button
                                type="button"
                                aria-label={`Fewer minutes for ${player.name}`}
                                disabled={!inn}
                                onClick={() =>
                                  updateMinutes(player, side, value - 2)
                                }
                                className="size-11 shrink-0 rounded-full bg-c1 disabled:opacity-40"
                              >
                                −
                              </button>
                              <span
                                className={`w-7 text-center tabular-nums ${
                                  locked.has(player.key) ? "text-c4" : ""
                                }`}
                              >
                                {Math.round(value)}
                              </span>
                              <button
                                type="button"
                                aria-label={`More minutes for ${player.name}`}
                                disabled={!inn}
                                onClick={() =>
                                  updateMinutes(player, side, value + 2)
                                }
                                className="size-11 shrink-0 rounded-full bg-c1 disabled:opacity-40"
                              >
                                +
                              </button>
                            </div>
                          );
                        })}
                      </div>
                    );
                  })}
                  <button
                    type="button"
                    onClick={() => setShowRoster((open) => !open)}
                    className="min-h-11 text-left font-medium text-c4"
                  >
                    {showRoster ? "Hide full roster" : "Show full roster"}
                  </button>
                  <p className="text-[14px] text-c3/70 min-[720px]:col-span-2">
                    Minutes you change are locked in gold. The rest of the team
                    adjusts so each side still plays 240.
                  </p>
                </div>
              ) : null}

              {scoreOpen &&
              (setup.engine.supports_score_target || setup.engine.mode === "off") ? (
                <div className="mt-4 space-y-4 border-t border-line pt-4">
                  <div className="flex flex-wrap gap-1">
                    <button
                      type="button"
                      aria-pressed={scoreMode === "engine"}
                      onClick={() => setScoreMode("engine")}
                      className={`min-h-11 rounded-full px-4 ${
                        scoreMode === "engine" ? "bg-c3 text-c1" : "bg-c1"
                      }`}
                    >
                      Engine decides
                    </button>
                    <button
                      type="button"
                      aria-pressed={scoreMode === "user"}
                      onClick={() => setScoreMode("user")}
                      className={`min-h-11 rounded-full px-4 ${
                        scoreMode === "user" ? "bg-c3 text-c1" : "bg-c1"
                      }`}
                    >
                      I'll set it
                    </button>
                  </div>
                  {scoreMode === "user" ? (
                    <>
                      <div className="grid gap-4 min-[720px]:grid-cols-2">
                        <label className="flex flex-col gap-1.5">
                          <span className="flex justify-between">
                            <span>Winner and margin</span>
                            <strong>
                              {homeMargin === 0
                                ? "Even"
                                : `${homeMargin < 0 ? setup.away.abbrev : setup.home.abbrev} by ${Math.abs(homeMargin)}`}
                            </strong>
                          </span>
                          <input
                            type="range"
                            min={-25}
                            max={25}
                            step={0.5}
                            value={homeMargin}
                            aria-label="Winner and margin"
                            onChange={(event) =>
                              setHomeMargin(Number(event.target.value))
                            }
                            className="h-11 w-full accent-c4"
                          />
                          <span className="text-[14px] text-c3/70">
                            Market:{" "}
                            {setup.market_margin == null
                              ? "none"
                              : `${setup.market_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by ${Math.abs(setup.market_margin)}`}
                          </span>
                        </label>
                        <label className="flex flex-col gap-1.5">
                          <span className="flex justify-between">
                            <span>Total points</span>
                            <strong>{total}</strong>
                          </span>
                          <input
                            type="range"
                            min={190}
                            max={260}
                            step={0.5}
                            value={total}
                            aria-label="Total points"
                            onChange={(event) =>
                              setTotal(Number(event.target.value))
                            }
                            className="h-11 w-full accent-c4"
                          />
                          <span className="text-[14px] text-c3/70">
                            Market: {setup.market_total ?? "none"}
                          </span>
                        </label>
                      </div>
                      <p className="text-[14px] text-c3/70">
                        Your score drives the player stats. Spread, total and
                        moneyline bets are left out, because the simulation would
                        only be repeating your own pick.
                      </p>
                    </>
                  ) : null}
                </div>
              ) : null}
            </section>

            {runError ? <p role="alert">{runError}</p> : null}
            {staleResults ? (
              <p>You changed the setup. The results below are from your last run.</p>
            ) : null}

            {run ? (
              <>
                {run.engine.is_placeholder ? (
                  <p className="rounded-[16px] border border-c4 px-4 py-3">
                    Sample results. These numbers come from a placeholder, not a
                    real simulation.
                  </p>
                ) : null}
                <section
                  aria-label="Projected score"
                  className="grid grid-cols-2 overflow-hidden rounded-[16px]"
                >
                  <ScoreSlab
                    name={setup.away.name}
                    abbrev={setup.away.abbrev}
                    logoUrl={simulationTeamLogoUrl(setup.away.abbrev, null)}
                    score={run.away_score}
                    win={run.away_win_pct}
                    align="end"
                  />
                  <ScoreSlab
                    name={setup.home.name}
                    abbrev={setup.home.abbrev}
                    logoUrl={simulationTeamLogoUrl(setup.home.abbrev, null)}
                    score={run.home_score}
                    win={run.home_win_pct}
                    align="start"
                  />
                </section>
                <div className="grid gap-4 min-[720px]:grid-cols-2">
                  <HistogramCard
                    title={`${run.home_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by ${Math.abs(run.home_margin).toFixed(1)}`}
                    note={
                      run.cover_pct == null
                        ? null
                        : `${setup.home.abbrev} covers ${Math.round(run.cover_pct * 100)}%`
                    }
                    bins={run.margin_hist}
                    market={run.market_margin}
                    marketLabel={
                      run.market_margin == null
                        ? null
                        : `Market: ${run.market_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by ${Math.abs(run.market_margin)}`
                    }
                    mid={0}
                    labelFor={(value) =>
                      value === 0
                        ? "Even"
                        : `${value < 0 ? setup.away.abbrev : setup.home.abbrev} by ${Math.abs(value)}`
                    }
                    ariaLabel="Simulated winning margins compared with the market spread"
                    colorFor={(start) =>
                      start >= 0
                        ? gamesNbaTeamColor(setup.home.abbrev, "#f3ebda")
                        : gamesNbaTeamColor(setup.away.abbrev, "#f3ebda")
                    }
                  />
                  <HistogramCard
                    title={`${run.total.toFixed(1)} total points`}
                    note={
                      run.over_pct == null
                        ? null
                        : `Over hits ${Math.round(run.over_pct * 100)}%`
                    }
                    bins={run.total_hist}
                    market={run.market_total}
                    marketLabel={
                      run.market_total == null ? null : `Market: ${run.market_total}`
                    }
                    labelFor={(value) => `${value}`}
                    ariaLabel="Simulated total points compared with the market total"
                    colorFor={() => "#a69c86"}
                  />
                </div>

                <section aria-label="Box score" className="rounded-[16px] bg-c2 p-4">
                  <div className="mb-3 flex flex-wrap justify-between gap-2">
                    <div className="flex gap-1">
                      {(["away", "home"] as const).map((side) => (
                        <button
                          key={side}
                          type="button"
                          aria-pressed={boxTeam === side}
                          onClick={() => setBoxTeam(side)}
                          className={`flex min-h-11 items-center gap-2 rounded-full px-4 font-semibold ${
                            boxTeam === side ? "bg-c3 text-c1" : "bg-c1"
                          }`}
                        >
                          <TeamAbbrevAvatar
                            abbrev={setup[side].abbrev}
                            logoUrl={simulationTeamLogoUrl(
                              setup[side].abbrev,
                              null,
                            )}
                            sizeClassName="size-5"
                          />
                          {setup[side].name}
                        </button>
                      ))}
                    </div>
                    <div className="flex flex-wrap gap-1">
                      <button
                        type="button"
                        aria-pressed={boxMode === "average"}
                        onClick={() => setBoxMode("average")}
                        className={`min-h-11 rounded-full px-4 ${
                          boxMode === "average" ? "bg-c3 text-c1" : "bg-c1"
                        }`}
                      >
                        Average
                      </button>
                      <button
                        type="button"
                        aria-pressed={boxMode === "game"}
                        onClick={() => setBoxMode("game")}
                        className={`min-h-11 rounded-full px-4 ${
                          boxMode === "game" ? "bg-c3 text-c1" : "bg-c1"
                        }`}
                      >
                        One game
                      </button>
                      {boxMode === "game" ? (
                        <button
                          type="button"
                          onClick={() =>
                            setGameIndex((index) => (index + 1) % run.runs)
                          }
                          className="min-h-11 px-3 text-c4"
                        >
                          Show another
                        </button>
                      ) : null}
                    </div>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[36rem] text-left tabular-nums">
                      <thead>
                        <tr className="text-[14px] text-c3/70">
                          <th className="sticky left-0 bg-c2 py-2 pr-2 text-left font-medium">
                            Player
                          </th>
                          <th className="px-1.5 py-2 text-right font-medium">MIN</th>
                          <th className="px-1.5 py-2 text-right font-medium">PTS</th>
                          <th className="px-1.5 py-2 text-right font-medium">REB</th>
                          <th className="px-1.5 py-2 text-right font-medium">AST</th>
                          <th className="px-1.5 py-2 text-right font-medium">3PM</th>
                          <th className="px-1.5 py-2 text-right font-medium">
                            Usual PTS range
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {boxRows.map((row) => (
                          <tr key={row.key} className="border-t border-line">
                            <th className="sticky left-0 bg-c2 py-2 pr-2 text-left font-normal">
                              {row.name}
                            </th>
                            <td className="px-1.5 py-2 text-right">
                              {Math.round(row.minutes)}
                            </td>
                            <td className="px-1.5 py-2 text-right font-semibold">
                              {"pts" in row ? row.pts.toFixed(1) : row.points}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {"reb" in row ? row.reb.toFixed(1) : row.rebounds}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {"ast" in row ? row.ast.toFixed(1) : row.assists}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {"threes" in row
                                ? Number(row.threes).toFixed(
                                    boxMode === "average" ? 1 : 0,
                                  )
                                : 0}
                            </td>
                            <td className="px-1.5 py-2 text-right text-c3/70">
                              {"pts_p10" in row
                                ? `${Math.round(row.pts_p10)}–${Math.round(row.pts_p90)}`
                                : "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                      {boxMode === "average" ? (
                        <tfoot>
                          <tr className="border-t border-c3/30 font-semibold">
                            <th className="sticky left-0 bg-c2 py-2 pr-2 text-left">
                              Total
                            </th>
                            <td className="px-1.5 py-2 text-right">
                              {Math.round(
                                boxRows.reduce((sum, row) => sum + row.minutes, 0),
                              )}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {boxRows
                                .reduce(
                                  (sum, row) =>
                                    sum + ("pts" in row ? row.pts : row.points),
                                  0,
                                )
                                .toFixed(1)}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {boxRows
                                .reduce(
                                  (sum, row) =>
                                    sum + ("reb" in row ? row.reb : row.rebounds),
                                  0,
                                )
                                .toFixed(1)}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {boxRows
                                .reduce(
                                  (sum, row) =>
                                    sum + ("ast" in row ? row.ast : row.assists),
                                  0,
                                )
                                .toFixed(1)}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {boxRows
                                .reduce((sum, row) => sum + row.threes, 0)
                                .toFixed(1)}
                            </td>
                            <td className="px-1.5 py-2 text-right text-c3/70">
                              {teamRange[0] != null && teamRange[1] != null
                                ? `${Math.round(teamRange[0])}–${Math.round(teamRange[1])}`
                                : "—"}
                            </td>
                          </tr>
                        </tfoot>
                      ) : oneGame ? (
                        <tfoot>
                          <tr className="border-t border-c3/30 font-semibold">
                            <th className="sticky left-0 bg-c2 py-2 pr-2 text-left">
                              Total
                            </th>
                            <td className="px-1.5 py-2 text-right">
                              {Math.round(
                                boxRows.reduce((sum, row) => sum + row.minutes, 0),
                              )}
                            </td>
                            <td className="px-1.5 py-2 text-right">
                              {boxTeam === "away"
                                ? oneGame.away_score
                                : oneGame.home_score}
                            </td>
                            <td className="px-1.5 py-2 text-right" colSpan={4} />
                          </tr>
                        </tfoot>
                      ) : null}
                    </table>
                  </div>
                </section>

                <section
                  aria-label="Best bets"
                  className="game-section rounded-[16px] bg-c2 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-[18px] font-semibold">
                      {run.engine.is_placeholder
                        ? `Sample bets at ${bookDisplayName(book)}`
                        : `Best value at ${bookDisplayName(book)}`}
                    </h2>
                    <div
                      className="flex flex-wrap gap-1"
                      role="group"
                      aria-label="Your book"
                    >
                      {books.map((name) => (
                        <button
                          key={name}
                          type="button"
                          aria-pressed={book === name}
                          onClick={() => {
                            setBook(name);
                            try {
                              localStorage.setItem(BOOK_KEY, name);
                            } catch {
                              // Private mode can block storage; the in-memory book still switches.
                            }
                          }}
                          className={`flex min-h-11 items-center gap-1.5 rounded-full border px-3 ${
                            book === name ? "border-c4" : "border-c3/20"
                          }`}
                        >
                          <OddsBookmakerLabel
                            sportsbook={name}
                            label={bookDisplayName(name)}
                          />
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1 py-3">
                    {MARKET_FILTERS.filter(
                      (item) =>
                        !(
                          (run.setup.score || run.engine.uses_market_lines) &&
                          item.id === "game"
                        ),
                    ).map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        aria-pressed={market === item.id}
                        onClick={() => setMarket(item.id)}
                        className={`min-h-11 rounded-full px-3.5 ${
                          market === item.id ? "bg-c3 text-c1" : "bg-c1"
                        }`}
                      >
                        {item.label}
                      </button>
                    ))}
                  </div>
                  {bets?.stale ? (
                    <p>{bookDisplayName(book)} odds are out of date</p>
                  ) : null}
                  {bets?.props_unavailable ? <p>{bets.props_message}</p> : null}
                  {bets?.lineup_changed ? (
                    <p className="text-[14px] text-c3/70">
                      You changed the lineups, but these odds still assume the
                      projected ones. Expect the edges to look bigger than they
                      are until the books react.
                    </p>
                  ) : null}
                  {run.setup.score ? (
                    <p className="text-[14px] text-c3/70">
                      Based on the score you set, so game lines are left out.
                    </p>
                  ) : null}
                  {run.engine.uses_market_lines && !run.setup.score ? (
                    <p className="text-[14px] text-c3/70">
                      This model starts from the market spread and total, so it
                      only rates player props.
                    </p>
                  ) : null}
                  {betsState === "loading" ? <p>Loading odds</p> : null}
                  {betsState === "error" ? <p>No odds yet</p> : null}
                  {!bets?.stale &&
                  betsState === "ready" &&
                  bets &&
                  bets.bets.length === 0 ? (
                    <p>No positive-EV bets</p>
                  ) : null}
                  {bets?.bets.length && filteredBets.length === 0 ? (
                    <p>No positive-EV bets in this market</p>
                  ) : null}
                  {visibleBets.length ? (
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[40rem] text-left tabular-nums">
                        <thead>
                          <tr className="text-[14px] text-c3/70">
                            <th className="sticky left-0 bg-c2 py-2 pr-2 text-left font-medium">
                              Bet
                            </th>
                            <th className="px-1.5 py-2 text-right font-medium">EV</th>
                            <th className="px-1.5 py-2 text-right font-medium">Odds</th>
                            <th className="px-1.5 py-2 text-right font-medium">
                              Simulated
                            </th>
                            <th className="px-1.5 py-2 text-right font-medium">
                              Implied
                            </th>
                            <th className="px-1.5 py-2 text-right font-medium">
                              Best price
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {visibleBets.map((row) => (
                            <tr
                              key={`${row.bet}-${row.side}-${row.line}`}
                              className="border-t border-line"
                            >
                              <th className="sticky left-0 bg-c2 py-2 pr-2 text-left font-normal">
                                <span className="block">
                                  {row.player_name ??
                                    `${setup.away.abbrev} at ${setup.home.abbrev}`}
                                </span>
                                <span className="block font-semibold">
                                  {betLabel(row.bet, row.player_name)}
                                </span>
                              </th>
                              <td className="px-1.5 py-2 text-right">
                                <span
                                  className={`inline-block min-w-[62px] rounded-full px-2 py-0.5 text-center font-semibold ${
                                    row.ev > (row.ev_error ?? 0)
                                      ? "bg-[#12362a] text-[#6fe3b0]"
                                      : "bg-c1 text-c3/70"
                                  }`}
                                >
                                  +{(row.ev * 100).toFixed(1)}%
                                </span>
                                {row.ev_error ? (
                                  <span className="block pt-0.5 text-[14px] text-c3/70">
                                    ±{(row.ev_error * 100).toFixed(1)}
                                  </span>
                                ) : null}
                              </td>
                              <td className="px-1.5 py-2 text-right">
                                {formatAmericanOdds(row.american)}
                              </td>
                              <td className="px-1.5 py-2 text-right">
                                {Math.round(row.simulated * 100)}%
                              </td>
                              <td className="px-1.5 py-2 text-right">
                                {Math.round(row.implied * 100)}%
                              </td>
                              <td className="px-1.5 py-2 text-right">
                                {bookDisplayName(row.best_price.book)}{" "}
                                {formatAmericanOdds(row.best_price.american)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : null}
                  {visibleBets.some((row) => row.ev_error) ? (
                    <p className="mt-2 text-[14px] text-c3/70">
                      ± is the random error from running a limited number of games.
                      Bets in green clear it. It doesn't cover mistakes in the
                      model itself.
                    </p>
                  ) : null}
                  {filteredBets.length > BETS_SHOWN ? (
                    <button
                      type="button"
                      onClick={() => setShowAllBets((open) => !open)}
                      className="mt-2 min-h-11 font-medium text-c4"
                    >
                      {showAllBets ? "Show fewer" : `Show all ${filteredBets.length}`}
                    </button>
                  ) : null}
                  <p className="mt-3 text-[14px] text-c3/70">
                    Run {runTime(run.as_of)}
                    {run.odds_as_of ? ` · Odds ${runTime(run.odds_as_of)}` : ""}
                    {run.data_date ? (
                      <>
                        {" · "}
                        <span className={run.data_stale ? "text-[#d4af37]" : undefined}>
                          Data {run.data_date}
                        </span>
                      </>
                    ) : null}
                  </p>
                </section>
              </>
            ) : null}
          </>
        ) : null}
      </section>
    </div>
  );
}

function ScoreSlab({
  name,
  abbrev,
  logoUrl,
  score,
  win,
  align,
}: {
  name: string;
  abbrev: string;
  logoUrl: string | null;
  score: number;
  win: number;
  align: "start" | "end";
}) {
  const color = resolveNbaTeamColor(abbrev, "#1e1c16");
  return (
    <div
      className={`flex flex-col p-4 min-[720px]:px-6 min-[720px]:py-[18px] ${slabInk(color)} ${
        align === "end" ? "items-end" : "items-start"
      }`}
      style={{ background: color }}
    >
      <span
        className={`flex items-center gap-2 font-semibold ${
          align === "end" ? "flex-row-reverse" : ""
        }`}
      >
        <TeamAbbrevAvatar
          abbrev={abbrev}
          logoUrl={logoUrl}
          sizeClassName="size-7"
        />
        {name}
      </span>
      <span className="text-[44px] font-semibold leading-none tabular-nums min-[720px]:text-[62px]">
        {Math.round(score)}
      </span>
      <span>{Math.round(win * 100)}% to win</span>
    </div>
  );
}

function HistogramCard({
  title,
  note,
  bins,
  market,
  marketLabel,
  mid,
  labelFor,
  ariaLabel,
  colorFor,
}: {
  title: string;
  note: string | null;
  bins: { start: number; end: number; count: number }[];
  market: number | null;
  marketLabel: string | null;
  /** Value to label between the two ends. Defaults to the middle of the range. */
  mid?: number;
  labelFor: (value: number) => string;
  ariaLabel: string;
  colorFor: (start: number) => string;
}) {
  const max = Math.max(...bins.map((bin) => bin.count), 1);
  const min = bins[0]?.start ?? 0;
  const maxEdge = bins[bins.length - 1]?.end ?? 1;
  const position = (value: number) =>
    ((value - min) / Math.max(maxEdge - min, 1)) * 100;
  const marker =
    market == null || market < min || market > maxEdge ? null : position(market);
  const midValue = mid ?? Math.round((min + maxEdge) / 2);
  const midPosition = position(midValue);
  return (
    <section className="game-section min-w-0 rounded-[16px] bg-c2 p-4">
      <div className="flex flex-wrap justify-between gap-2">
        <h2 className="text-[18px] font-semibold">{title}</h2>
        {note ? <span>{note}</span> : null}
      </div>
      <div
        role="img"
        aria-label={ariaLabel}
        className="relative mt-6 flex h-32 items-end gap-0.5 border-b border-c3/30"
      >
        {bins.map((bin) => (
          <span
            key={bin.start}
            title={`${bin.start} to ${bin.end}`}
            className="flex-1 rounded-t-sm"
            style={{
              height: `${(bin.count / max) * 100}%`,
              background: colorFor(bin.start),
            }}
          />
        ))}
        {marker != null ? (
          <>
            <span
              className="absolute bottom-0 top-[-4px] border-l-2 border-dashed border-c3"
              style={{ left: `${marker}%` }}
            />
            {marketLabel ? (
              <span
                className="absolute -top-6 -translate-x-1/2 whitespace-nowrap text-[14px]"
                style={{ left: `${Math.min(Math.max(marker, 22), 78)}%` }}
              >
                {marketLabel}
              </span>
            ) : null}
          </>
        ) : null}
      </div>
      <div className="relative mt-1 flex justify-between text-[14px] text-c3/70">
        <span>{labelFor(min)}</span>
        {midPosition > 30 && midPosition < 70 ? (
          <span
            className="absolute -translate-x-1/2"
            style={{ left: `${midPosition}%` }}
          >
            {labelFor(midValue)}
          </span>
        ) : null}
        <span>{labelFor(maxEdge)}</span>
      </div>
    </section>
  );
}
