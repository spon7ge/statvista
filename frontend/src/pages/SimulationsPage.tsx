import { Fragment, useEffect, useMemo, useRef, useState } from "react";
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
  fetchNbaOdds,
  fetchNbaSimulationBets,
  fetchNbaSimulationGame,
  fetchNbaSimulationGames,
  fetchNbaSimulationReady,
  fetchNbaSimulationSetup,
  postNbaSimulation,
  type ApiNbaOddsGame,
  type ApiSimulationBets,
  type ApiSimulationGame,
  type ApiSimulationPlayer,
  type ApiSimulationRun,
  type ApiSimulationSetup,
} from "@/shared/lib/api";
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

function useWideSetup(): boolean {
  const [wide, setWide] = useState(() =>
    typeof window.matchMedia !== "function"
      ? true
      : window.matchMedia(WIDE_GAMES_QUERY).matches,
  );

  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(WIDE_GAMES_QUERY);
    function sync() {
      setWide(media.matches);
    }
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  return wide;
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

type ScoreMode = "vegas" | "model" | "custom";
type Side = "away" | "home";
type Starters = Record<Side, string[]>;

type RunRequest = {
  minutes: Record<string, number>;
  score: { home_margin: number; total: number } | null;
  score_mode: ScoreMode;
  starters: Partial<Starters> | null;
};

const DEFAULT_REQUEST: RunRequest = {
  minutes: {},
  score: null,
  score_mode: "vegas",
  starters: null,
};

type UpcomingTeam = {
  abbrev: string;
  name: string;
  logoUrl: string | null;
};

type UpcomingGame = {
  id: string;
  start: string;
  status: string;
  away: UpcomingTeam;
  home: UpcomingTeam;
  date: string;
  spread: string | null;
  awayScore: number | null;
  homeScore: number | null;
  modelAwayScore: number | null;
  modelHomeScore: number | null;
  pregameSaved: boolean;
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

function canonicalSimulationAbbrev(abbrev: string): string {
  const key = abbrev.trim().toUpperCase();
  return ESPN_LOGO_ABBREV[key] ?? key;
}

function simulationTeamLogoUrl(
  abbrev: string,
  logoUrl: string | null | undefined,
): string | null {
  const fromFeed = resolveNbaDisplayLogoUrl(abbrev, logoUrl ?? null);
  if (fromFeed) return fromFeed;
  return nbaTeamLogoUrl(canonicalSimulationAbbrev(abbrev));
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

function gameWhen(game: UpcomingGame): string {
  if (game.status === "live") return "Live";
  if (game.status === "halftime") return "Halftime";
  if (game.status === "final") return "Final";
  return formatTip(game.start);
}

function formatScore(value: number | null | undefined): string {
  return value == null ? "" : String(Math.round(value));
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

function listedOut(player: ApiSimulationPlayer): boolean {
  const text = (player.injury_status || "").trim().toLowerCase();
  return text === "out" || text.startsWith("out ");
}

function defaultFive(
  players: ApiSimulationPlayer[],
  minutes: Record<string, number>,
): string[] {
  const available = players.filter(
    (player) => !listedOut(player) && (minutes[player.key] ?? player.default_minutes) > 0,
  );
  const projected = available.filter((player) => player.starter);
  const rest = available
    .filter((player) => !player.starter)
    .sort(
      (left, right) =>
        (minutes[right.key] ?? right.default_minutes) -
        (minutes[left.key] ?? left.default_minutes),
    );
  return [...projected, ...rest].slice(0, 5).map((player) => player.key);
}

function defaultStarters(
  setup: ApiSimulationSetup,
  minutes: Record<string, number>,
): Starters {
  return {
    away: defaultFive(setup.away.players, minutes),
    home: defaultFive(setup.home.players, minutes),
  };
}

function sameFive(left: string[], right: string[]): boolean {
  if (left.length !== right.length) return false;
  const other = new Set(right);
  return left.every((key) => other.has(key));
}

function changedStarters(
  setup: ApiSimulationSetup,
  starters: Starters,
): Partial<Starters> | null {
  const projected = defaultStarters(setup, defaultMinutes(setup));
  const payload: Partial<Starters> = {};
  for (const side of ["away", "home"] as const) {
    if (!sameFive(starters[side], projected[side])) payload[side] = starters[side];
  }
  return payload.away || payload.home ? payload : null;
}

function changeCount(
  setup: ApiSimulationSetup,
  minutes: Record<string, number>,
  starters: Starters,
): number {
  const projected = defaultStarters(setup, defaultMinutes(setup));
  const starterKeys = new Set([...starters.away, ...starters.home]);
  const projectedKeys = new Set([...projected.away, ...projected.home]);
  let count = 0;
  for (const player of [...setup.away.players, ...setup.home.players]) {
    const minutesChanged =
      Math.abs((minutes[player.key] ?? 0) - player.default_minutes) > 0.05;
    const starterChanged = starterKeys.has(player.key) !== projectedKeys.has(player.key);
    if (minutesChanged || starterChanged) count += 1;
  }
  return count;
}

function initialScoreMode(setup: ApiSimulationSetup): ScoreMode {
  if (!setup.engine.uses_market_lines) return "model";
  if (setup.market_margin == null || setup.market_total == null) return "model";
  return "vegas";
}

function marketLine(setup: ApiSimulationSetup): string {
  const margin = setup.market_margin;
  const total = setup.market_total;
  if (margin == null || total == null) return "";
  const team = margin >= 0 ? setup.home.abbrev : setup.away.abbrev;
  return `${team} by ${Math.abs(margin)}, total ${total}`;
}

function averagesLabel(player: ApiSimulationPlayer): string {
  if (player.pts == null && player.reb == null && player.ast == null) return "—";
  const part = (value: number | null | undefined) =>
    value == null ? "—" : value.toFixed(1);
  return `${part(player.pts)} / ${part(player.reb)} / ${part(player.ast)}`;
}

function runMode(run: ApiSimulationRun): ScoreMode {
  if (run.score_mode === "vegas" || run.score_mode === "model" || run.score_mode === "custom") {
    return run.score_mode;
  }
  if (run.setup.score_mode === "vegas" || run.setup.score_mode === "model" || run.setup.score_mode === "custom") {
    return run.setup.score_mode;
  }
  if (run.setup.score) return "custom";
  return run.engine.uses_market_lines ? "vegas" : "model";
}

function modeCaption(mode: ScoreMode): string {
  if (mode === "model") return "using My model.";
  if (mode === "custom") return "following the score you set.";
  return "following the Vegas line.";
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

function lastRunClock(stamp: string): string {
  const date = new Date(stamp);
  if (Number.isNaN(date.getTime())) return stamp;
  return new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function easternHourNow(): number {
  const hour = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    hour: "numeric",
    hourCycle: "h23",
  }).format(new Date());
  return Number(hour);
}

function tabVisible(): boolean {
  return typeof document === "undefined" || document.visibilityState === "visible";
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
  const [scoreMode, setScoreMode] = useState<ScoreMode>("vegas");
  const [starters, setStarters] = useState<Starters>({ away: [], home: [] });
  const [selected, setSelected] = useState<{ side: Side; key: string } | null>(null);
  const [promotions, setPromotions] = useState<Record<string, string>>({});
  const [phoneSide, setPhoneSide] = useState<Side>("away");
  const [homeMargin, setHomeMargin] = useState(0);
  const [total, setTotal] = useState(220);
  const [showRoster, setShowRoster] = useState(false);
  const [run, setRun] = useState<ApiSimulationRun | null>(null);
  const [readyMissing, setReadyMissing] = useState(false);
  const [readyError, setReadyError] = useState(false);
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
  const customRuns = setup?.engine.custom_runs !== false;
  const gameBets = setup?.engine.game_bets !== false;
  const visitor = setup != null && setup.engine.custom_runs === false;
  const lastRunId = useRef<string | null>(null);
  const wideSetup = useWideSetup();

  useEffect(() => {
    let cancelled = false;
    async function loadGames(keepPage: boolean) {
      try {
        const [listed, odds] = await Promise.all([
          fetchNbaSimulationGames(),
          fetchNbaOdds().catch(() => null),
        ]);
        const upcoming: UpcomingGame[] = [];
        for (const game of listed.games) {
          const id = game.espn_event_id || game.id;
          const date = game.game_date;
          const oddsGame = (
            odds?.book_boards?.length ? odds.book_boards : odds?.games
          )?.find(
            (row) =>
              canonicalSimulationAbbrev(row.away_abbrev) ===
                canonicalSimulationAbbrev(game.away.abbrev) &&
              canonicalSimulationAbbrev(row.home_abbrev) ===
                canonicalSimulationAbbrev(game.home.abbrev) &&
              (!row.game_date || row.game_date === date),
          );
          upcoming.push({
            id,
            start: game.start_time_et,
            status: game.status || "scheduled",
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
            awayScore: game.away_score ?? null,
            homeScore: game.home_score ?? null,
            modelAwayScore: game.model_away_score ?? null,
            modelHomeScore: game.model_home_score ?? null,
            pregameSaved: game.pregame_saved === true,
          });
        }
        if (!cancelled) {
          setGames(upcoming);
          if (!keepPage) setGamePageStart(0);
          setGamesState(upcoming.length ? "ready" : "empty");
        }
      } catch {
        if (!cancelled) setGamesState("error");
      }
    }
    void loadGames(false);
    const timer = window.setInterval(() => {
      if (tabVisible()) void loadGames(true);
    }, 5 * 60 * 1000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    const token = ++runToken.current;
    setSetup(null);
    setSetupError(null);
    setRun(null);
    setReadyMissing(false);
    setReadyError(false);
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
        const nextMinutes = defaultMinutes(payload);
        setMinutes(nextMinutes);
        setLocked(new Set());
        setStarters(defaultStarters(payload, nextMinutes));
        setSelected(null);
        setPromotions({});
        setPhoneSide("away");
        setHomeMargin(payload.market_margin ?? 0);
        setTotal(payload.market_total ?? 220);
        setScoreMode(initialScoreMode(payload));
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
            if (cancelled || token !== runToken.current) return;
            if (!ready) {
              setReadyMissing(true);
              setReadyError(false);
              return;
            }
            setReadyMissing(false);
            setReadyError(false);
            setRunRequest({
              minutes: {},
              score: null,
              score_mode: runMode(ready),
              starters: null,
            });
            setRun(ready);
          })
          .catch(() => {
            if (cancelled || token !== runToken.current) return;
            setReadyError(true);
          });
      })
      .catch((error: Error & { status?: number }) => {
        if (cancelled) return;
        setSetupError(
          error.status === 404
            ? "This game isn't available yet."
            : "Could not load this game.",
        );
      });
    return () => {
      cancelled = true;
    };
  }, [gameId]);

  useEffect(() => {
    if (!gameId || !setup) return;
    const timer = window.setInterval(() => {
      if (!tabVisible()) return;
      fetchNbaSimulationReady(gameId)
        .then((ready) => {
          if (!ready) return;
          setRun((current) => {
            if (
              current &&
              current.run_id === ready.run_id &&
              current.updating === ready.updating
            ) {
              return current;
            }
            return ready;
          });
        })
        .catch(() => {
          // A missing result is normal until the first run finishes.
        });
    }, 60_000);
    return () => window.clearInterval(timer);
  }, [gameId, setup]);

  useEffect(() => {
    if (!run || !gameId) {
      lastRunId.current = run?.run_id ?? null;
      return;
    }
    const previous = lastRunId.current;
    lastRunId.current = run.run_id;
    if (!previous || previous === run.run_id) return;
    let cancelled = false;
    fetchNbaSimulationSetup(gameId)
      .then((payload) => {
        if (cancelled) return;
        setSetup(payload);
        const nextMinutes = defaultMinutes(payload);
        setMinutes(nextMinutes);
        setStarters(defaultStarters(payload, nextMinutes));
      })
      .catch(() => {
        // Keep the lineups already on screen if setup cannot reload.
      });
    return () => {
      cancelled = true;
    };
  }, [run?.run_id, gameId]);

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
            if (setup?.engine.custom_runs === false) {
              const ready = await fetchNbaSimulationReady(gameId);
              if (!cancelled && ready) setRun(ready);
              return;
            }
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
  }, [run?.run_id, book, gameId, setup?.engine.custom_runs]);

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
      .catch(async (error: Error & { status?: number }) => {
        if (error.status === 404 && gameId && setup?.engine.custom_runs === false) {
          try {
            const ready = await fetchNbaSimulationReady(gameId);
            if (!cancelled && ready) setRun(ready);
            return;
          } catch {
            if (!cancelled) setOneGame(null);
            return;
          }
        }
        if (!cancelled) setOneGame(null);
      });
    return () => {
      cancelled = true;
    };
  }, [run?.run_id, boxMode, gameIndex, gameId, setup?.engine.custom_runs]);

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
  const oddsMissing =
    usesMarket &&
    setup != null &&
    (setup.market_margin == null || setup.market_total == null);
  const changes = setup ? changeCount(setup, minutes, starters) : 0;
  const request: RunRequest = {
    minutes: setup ? lockedPayload(setup, minutes, locked) : {},
    score: scoreMode === "custom" ? { home_margin: homeMargin, total } : null,
    score_mode: scoreMode,
    starters: setup ? changedStarters(setup, starters) : null,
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

  function resetSetup() {
    if (!setup) return;
    const nextMinutes = defaultMinutes(setup);
    setMinutes(nextMinutes);
    setLocked(new Set());
    setStarters(defaultStarters(setup, nextMinutes));
    setSelected(null);
    setPromotions({});
  }

  function swapPlayers(side: Side, first: string, second: string) {
    if (!setup) return;
    const nextStarters = { ...starters, [side]: [...starters[side]] };
    const firstStarter = nextStarters[side].includes(first);
    const secondStarter = nextStarters[side].includes(second);
    if (firstStarter === secondStarter) return;
    const starterKey = firstStarter ? first : second;
    const benchKey = firstStarter ? second : first;
    nextStarters[side] = nextStarters[side].map((key) =>
      key === starterKey ? benchKey : key,
    );
    const nextMinutes = {
      ...minutes,
      [first]: minutes[second] ?? 0,
      [second]: minutes[first] ?? 0,
    };
    const nextLocked = new Set(locked).add(first).add(second);
    setStarters(nextStarters);
    setLocked(nextLocked);
    setMinutes(rescaleTeam(setup[side].players, nextMinutes, nextLocked));
    setSelected(null);
  }

  function ruleOut(player: ApiSimulationPlayer, side: Side) {
    if (!setup) return;
    const wasStarter = starters[side].includes(player.key);
    let promoted: string | null = null;
    const nextStarters = { ...starters, [side]: [...starters[side]] };
    if (wasStarter) {
      const bench = setup[side].players
        .filter(
          (row) =>
            !listedOut(row) &&
            (minutes[row.key] ?? 0) > 0 &&
            !nextStarters[side].includes(row.key) &&
            row.key !== player.key,
        )
        .sort((left, right) => (minutes[right.key] ?? 0) - (minutes[left.key] ?? 0));
      promoted = bench[0]?.key ?? null;
      nextStarters[side] = nextStarters[side].map((key) =>
        key === player.key ? promoted ?? key : key,
      );
    }
    const nextLocked = new Set(locked).add(player.key);
    const nextMinutes = { ...minutes, [player.key]: 0 };
    setStarters(nextStarters);
    if (promoted) setPromotions((current) => ({ ...current, [player.key]: promoted as string }));
    setLocked(nextLocked);
    setMinutes(rescaleTeam(setup[side].players, nextMinutes, nextLocked));
    setSelected(null);
  }

  function putBack(player: ApiSimulationPlayer, side: Side) {
    if (!setup) return;
    const promoted = promotions[player.key];
    const nextStarters = { ...starters, [side]: [...starters[side]] };
    if (promoted) {
      nextStarters[side] = nextStarters[side].map((key) =>
        key === promoted ? player.key : key,
      );
    }
    const nextLocked = new Set(locked);
    nextLocked.delete(player.key);
    const nextMinutes = {
      ...minutes,
      [player.key]: player.default_minutes,
    };
    setStarters(nextStarters);
    setPromotions((current) => {
      const next = { ...current };
      delete next[player.key];
      return next;
    });
    setLocked(nextLocked);
    setMinutes(rescaleTeam(setup[side].players, nextMinutes, nextLocked));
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
  const selectedGame = games.find((game) => game.id === gameId) ?? null;
  const finishedGame =
    selectedGame?.status === "final" || setup?.status === "final";
  const startedGame =
    (selectedGame != null && selectedGame.status !== "scheduled") ||
    (setup != null && setup.status !== "scheduled");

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

        {gamesState === "loading" ? <p>Loading today's games</p> : null}
        {gamesState === "empty" ? (
          <p>
            New games appear when RotoWire posts projected lineups, usually
            around midnight Eastern.
          </p>
        ) : null}
        {gamesState === "error" ? <p>Today's games are unavailable.</p> : null}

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
                    <span className="text-[14px] text-c3/70">{gameWhen(game)}</span>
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
                    {game.status !== "final" && game.spread ? (
                      <span className="text-[14px] text-c3/70">{game.spread}</span>
                    ) : null}
                    {game.status === "final" ? (
                      game.pregameSaved ? (
                        <span className="text-[14px] text-c3/70">
                          Model {formatScore(game.modelAwayScore)}-{formatScore(game.modelHomeScore)}
                          {" · "}
                          Final {game.awayScore}-{game.homeScore}
                        </span>
                      ) : (
                        <span className="text-[14px] text-c3/70">Pregame prediction was not saved</span>
                      )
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
            <div
              className={
                visitor
                  ? "grid gap-4 [grid-template-areas:'tabs'_'team'] min-[720px]:grid-cols-2 min-[720px]:[grid-template-areas:'away_home']"
                  : "grid gap-4 [grid-template-areas:'ctl'_'tabs'_'team'] min-[720px]:grid-cols-2 min-[720px]:[grid-template-areas:'ctl_ctl'_'away_home'] min-[1240px]:grid-cols-[minmax(0,1fr)_176px_minmax(0,1fr)] min-[1240px]:[grid-template-areas:'away_ctl_home']"
              }
            >
              {customRuns ? (
              <section
                aria-label="Set up the simulation"
                className="flex flex-col gap-4 [grid-area:ctl] min-[1240px]:pt-3"
              >
                <button
                  type="button"
                  onClick={() => void runGames()}
                  disabled={engineOff || running}
                  className="min-h-[52px] w-full rounded-full bg-c4 px-4 font-semibold text-c1 disabled:opacity-60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4"
                >
                  {engineOff
                    ? "Coming soon"
                    : running
                      ? `Running… ${runSeconds}s`
                      : "Simulate game"}
                </button>
                <div className="flex flex-col gap-2">
                  <span id="score-label" className="font-semibold">
                    Score
                  </span>
                  <div
                    role="group"
                    aria-labelledby="score-label"
                    className="flex gap-1 min-[1240px]:flex-col min-[1240px]:gap-1.5"
                  >
                    {usesMarket ? (
                      <button
                        type="button"
                        aria-pressed={scoreMode === "vegas"}
                        disabled={oddsMissing}
                        onClick={() => setScoreMode("vegas")}
                        className={`min-h-11 flex-1 rounded-full px-2 font-medium disabled:opacity-40 min-[1240px]:flex-none ${
                          scoreMode === "vegas" ? "bg-c3 text-c1" : "bg-c2"
                        }`}
                      >
                        Vegas line
                      </button>
                    ) : null}
                    <button
                      type="button"
                      aria-pressed={scoreMode === "model"}
                      onClick={() => setScoreMode("model")}
                      className={`min-h-11 flex-1 rounded-full px-2 font-medium min-[1240px]:flex-none ${
                        scoreMode === "model" ? "bg-c3 text-c1" : "bg-c2"
                      }`}
                    >
                      My model
                    </button>
                    <button
                      type="button"
                      aria-pressed={scoreMode === "custom"}
                      onClick={() => setScoreMode("custom")}
                      className={`min-h-11 flex-1 rounded-full px-2 font-medium min-[1240px]:flex-none ${
                        scoreMode === "custom" ? "bg-c3 text-c1" : "bg-c2"
                      }`}
                    >
                      Custom
                    </button>
                  </div>
                  {oddsMissing ? (
                    <p className="text-[14px] leading-[1.45] text-c3/70">
                      Odds for this game aren't out yet.
                    </p>
                  ) : scoreMode === "vegas" ? (
                    <p className="text-[14px] leading-[1.45] text-c3/70">
                      The average score follows the sportsbooks: {marketLine(setup)}.
                      {changes
                        ? " Your lineup changes only move player stats. Choose My model to move the score too."
                        : ""}
                    </p>
                  ) : scoreMode === "model" ? (
                    <p className="text-[14px] leading-[1.45] text-c3/70">
                      The score comes from each team's pace, minutes and player
                      stats. The sportsbook line isn't used.
                    </p>
                  ) : (
                    <p className="text-[14px] leading-[1.45] text-c3/70">
                      The average score follows the margin and total you set.
                    </p>
                  )}
                  {scoreMode === "custom" ? (
                    <div className="grid gap-4">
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
                          onChange={(event) => setTotal(Number(event.target.value))}
                          className="h-11 w-full accent-c4"
                        />
                      </label>
                    </div>
                  ) : null}
                </div>
                {changes ? (
                  <button
                    type="button"
                    onClick={resetSetup}
                    className="min-h-11 self-start font-medium text-c4"
                  >
                    Reset {changes} {changes === 1 ? "change" : "changes"}
                  </button>
                ) : null}
              </section>
              ) : null}
              {wideSetup ? null : (
                <div className="flex gap-1 [grid-area:tabs]">
                  {(["away", "home"] as const).map((side) => (
                    <button
                      key={side}
                      type="button"
                      aria-pressed={phoneSide === side}
                      onClick={() => setPhoneSide(side)}
                      className={`min-h-11 flex-1 rounded-full font-semibold ${
                        phoneSide === side ? "bg-c3 text-c1" : "bg-c2"
                      }`}
                    >
                      {setup[side].name}
                    </button>
                  ))}
                </div>
              )}
              {(["away", "home"] as const).map((side) => (
                <div
                  key={side}
                  className={`${
                    side === "away" ? "[grid-area:away]" : "[grid-area:home]"
                  } ${wideSetup || phoneSide === side ? "" : "hidden"} max-[719px]:[grid-area:team]`}
                >
                  <TeamLineupCard
                    side={side}
                    team={setup[side]}
                    logoUrl={simulationTeamLogoUrl(setup[side].abbrev, null)}
                    minutes={minutes}
                    locked={locked}
                    starters={starters[side]}
                    selectedKey={selected?.side === side ? selected.key : null}
                    showRoster={showRoster}
                    onSelect={(key) =>
                      setSelected((current) =>
                        current?.side === side && current.key === key
                          ? null
                          : { side, key },
                      )
                    }
                    onMinutes={(player, next) => updateMinutes(player, side, next)}
                    onSwap={(benchKey) => {
                      if (selected?.side === side) {
                        swapPlayers(side, selected.key, benchKey);
                      }
                    }}
                    onRuleOut={(player) => ruleOut(player, side)}
                    onPutBack={(player) => putBack(player, side)}
                    readOnly={visitor}
                  />
                </div>
              ))}
            </div>
            <button
              type="button"
              onClick={() => setShowRoster((open) => !open)}
              className="min-h-11 text-left font-medium text-c4"
            >
              {showRoster ? "Hide full roster" : "Show full roster"}
            </button>
            {customRuns ? (
            <p className="text-[14px] text-c3/70">
              Tap a player to swap them, change their minutes or rule them out.
              The rest of the team adjusts to 240 minutes.
            </p>
            ) : null}
            {customRuns && !run && !wideSetup ? (
              <button
                type="button"
                onClick={() => void runGames()}
                disabled={engineOff || running}
                className="min-h-[52px] w-full rounded-full bg-c4 px-4 font-semibold text-c1 disabled:opacity-60"
              >
                {engineOff
                  ? "Coming soon"
                  : running
                    ? `Running… ${runSeconds}s`
                    : "Simulate game"}
              </button>
            ) : null}

            {runError ? <p role="alert">{runError}</p> : null}
            {customRuns && staleResults ? (
              <p>You changed the setup. The results below are from your last run.</p>
            ) : null}
            {readyError ? (
              <p role="alert">Could not load the pregame prediction.</p>
            ) : null}
            {finishedGame && readyMissing && !run && !readyError ? (
              <p>The pregame prediction was not saved.</p>
            ) : null}
            {visitor && !run && !finishedGame ? (
              <p>
                {easternHourNow() < 9
                  ? "Results are usually ready by 9 AM Eastern."
                  : "The simulation for this game is still running."}
              </p>
            ) : null}
            {visitor && run?.updating ? (
              <p>A lineup changed. New results are on the way.</p>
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
                {finishedGame &&
                run.actual_away_score != null &&
                run.actual_home_score != null ? (
                  <p>
                    Actual {run.actual_away_score}-{run.actual_home_score}
                  </p>
                ) : null}
                {finishedGame && run.close_margin != null ? (
                  <p>
                    Close: {run.close_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by{" "}
                    {Math.abs(run.close_margin)}
                  </p>
                ) : null}
                {finishedGame && run.close_total != null ? (
                  <p>Close total {run.close_total}</p>
                ) : null}
                <p className="text-[14px] text-c3/70">
                  {visitor
                    ? `Average of ${run.runs.toLocaleString("en-US")} simulated games, using My model.`
                    : `Average of ${run.runs.toLocaleString("en-US")} simulated games, ${modeCaption(runMode(run))}`}
                </p>
                {visitor ? (
                  <p className="text-[14px] text-c3/70">
                    Last run {lastRunClock(run.as_of)}.{" "}
                    {startedGame
                      ? "The last pre-tip run is kept."
                      : "Runs again when RotoWire changes a lineup."}
                  </p>
                ) : null}
                <div className="grid gap-4 min-[720px]:grid-cols-2">
                  <HistogramCard
                    title={`${run.home_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by ${Math.abs(run.home_margin).toFixed(1)}`}
                    note={
                      run.cover_pct == null
                        ? null
                        : `${setup.home.abbrev} covers ${Math.round(run.cover_pct * 100)}%`
                    }
                    bins={run.margin_hist}
                    market={finishedGame ? run.close_margin ?? null : run.market_margin}
                    marketLabel={
                      finishedGame
                        ? run.close_margin == null
                          ? null
                          : `Close: ${run.close_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by ${Math.abs(run.close_margin)}`
                        : run.market_margin == null
                          ? null
                          : `Vegas: ${run.market_margin >= 0 ? setup.home.abbrev : setup.away.abbrev} by ${Math.abs(run.market_margin)}`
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
                    market={finishedGame ? run.close_total ?? null : run.market_total}
                    marketLabel={
                      finishedGame
                        ? run.close_total == null
                          ? null
                          : `Close: ${run.close_total}`
                        : run.market_total == null
                          ? null
                          : `Vegas: ${run.market_total}`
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
                        {(["Starters", "Bench"] as const).map((group) => {
                          const starterKeys = new Set(
                            run.setup.starters?.[boxTeam] ??
                              setup[boxTeam].players
                                .filter((player) => player.starter)
                                .map((player) => player.key),
                          );
                          const rows = boxRows.filter((row) =>
                            group === "Starters"
                              ? starterKeys.has(row.key)
                              : !starterKeys.has(row.key),
                          );
                          if (!rows.length) return null;
                          const sum = (pick: (row: (typeof rows)[number]) => number) =>
                            rows.reduce((total, row) => total + pick(row), 0);
                          return (
                            <Fragment key={group}>
                              <tr className="border-t border-line font-semibold text-c4">
                                <th className="sticky left-0 bg-c2 py-2 pr-2 text-left">
                                  {group}
                                </th>
                                <td className="px-1.5 py-2 text-right">
                                  {Math.round(sum((row) => row.minutes))}
                                </td>
                                <td className="px-1.5 py-2 text-right">
                                  {sum((row) =>
                                    "pts" in row ? row.pts : row.points,
                                  ).toFixed(boxMode === "average" ? 1 : 0)}
                                </td>
                                <td className="px-1.5 py-2 text-right">
                                  {sum((row) =>
                                    "reb" in row ? row.reb : row.rebounds,
                                  ).toFixed(boxMode === "average" ? 1 : 0)}
                                </td>
                                <td className="px-1.5 py-2 text-right">
                                  {sum((row) =>
                                    "ast" in row ? row.ast : row.assists,
                                  ).toFixed(boxMode === "average" ? 1 : 0)}
                                </td>
                                <td className="px-1.5 py-2 text-right">
                                  {sum((row) => row.threes).toFixed(
                                    boxMode === "average" ? 1 : 0,
                                  )}
                                </td>
                                <td className="px-1.5 py-2 text-right"> </td>
                              </tr>
                              {rows.map((row) => (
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
                            </Fragment>
                          );
                        })}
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
                        item.id !== "game" ||
                        (gameBets && runMode(run) === "model"),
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
                  {run.updating || bets?.updating ? (
                    <p>Bets are back when the new run finishes.</p>
                  ) : null}
                  {!(run.updating || bets?.updating) && bets?.stale ? (
                    <p>{bookDisplayName(book)} odds are out of date</p>
                  ) : null}
                  {bets?.props_unavailable ? <p>{bets.props_message}</p> : null}
                  {customRuns && bets?.lineup_changed ? (
                    <p className="text-[14px] text-c3/70">
                      You changed the lineups, but these odds still assume the
                      projected ones. Expect the edges to look bigger than they
                      are until the books react.
                    </p>
                  ) : null}
                  {runMode(run) !== "model" ? (
                    <p className="text-[14px] text-c3/70">
                      Spread, total and moneyline bets are only rated with My
                      model, because this score was set in advance.
                    </p>
                  ) : null}
                  {!(run.updating || bets?.updating) && betsState === "loading" ? (
                    <p>Loading odds</p>
                  ) : null}
                  {!(run.updating || bets?.updating) && betsState === "error" ? (
                    <p>No odds yet</p>
                  ) : null}
                  {!(run.updating || bets?.updating) &&
                  !bets?.stale &&
                  betsState === "ready" &&
                  bets &&
                  bets.bets.length === 0 ? (
                    <p>No positive-EV bets</p>
                  ) : null}
                  {!(run.updating || bets?.updating) &&
                  bets?.bets.length &&
                  filteredBets.length === 0 ? (
                    <p>No positive-EV bets in this market</p>
                  ) : null}
                  {!(run.updating || bets?.updating) && visibleBets.length ? (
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

function TeamLineupCard({
  side,
  team,
  logoUrl,
  minutes,
  locked,
  starters,
  selectedKey,
  showRoster,
  onSelect,
  onMinutes,
  onSwap,
  onRuleOut,
  onPutBack,
  readOnly = false,
}: {
  side: Side;
  team: { abbrev: string; name: string; players: ApiSimulationPlayer[] };
  logoUrl: string | null;
  minutes: Record<string, number>;
  locked: Set<string>;
  starters: string[];
  selectedKey: string | null;
  showRoster: boolean;
  onSelect: (key: string) => void;
  onMinutes: (player: ApiSimulationPlayer, next: number) => void;
  onSwap: (key: string) => void;
  onRuleOut: (player: ApiSimulationPlayer) => void;
  onPutBack: (player: ApiSimulationPlayer) => void;
  readOnly?: boolean;
}) {
  const color = resolveNbaTeamColor(team.abbrev, "#1e1c16");
  const byKey = new Map(team.players.map((player) => [player.key, player]));
  const starterPlayers = starters
    .map((key) => byKey.get(key))
    .filter((player): player is ApiSimulationPlayer => Boolean(player));
  const outPlayers = team.players.filter((player) => {
    if (listedOut(player)) return true;
    // A player the user ruled out, or set to 0 minutes. A 0-minute roster
    // player who was never projected stays behind "Show full roster".
    return player.default_minutes > 0 && (minutes[player.key] ?? 0) <= 0;
  });
  const outKeys = new Set(outPlayers.map((player) => player.key));
  const benchPlayers = team.players
    .filter(
      (player) =>
        !starters.includes(player.key) &&
        !outKeys.has(player.key) &&
        (player.in_rotation || (minutes[player.key] ?? 0) > 0),
    )
    .sort(
      (left, right) => (minutes[right.key] ?? 0) - (minutes[left.key] ?? 0),
    );
  const rosterPlayers = showRoster
    ? team.players.filter(
        (player) =>
          !starters.includes(player.key) &&
          !outKeys.has(player.key) &&
          !benchPlayers.some((row) => row.key === player.key),
      )
    : [];
  const selected = selectedKey ? byKey.get(selectedKey) : undefined;
  const selectedIsStarter = selected ? starters.includes(selected.key) : false;

  function row(
    player: ApiSimulationPlayer,
    index: number | null,
    group: "starters" | "bench" | "out" | "roster",
  ) {
    const value = minutes[player.key] ?? 0;
    const selectedHere = selectedKey === player.key;
    const canSwap =
      !readOnly &&
      selected != null &&
      selectedKey !== player.key &&
      group !== "out" &&
      ((selectedIsStarter && (group === "bench" || group === "roster")) ||
        (!selectedIsStarter && group === "starters"));
    return (
      <div
        key={player.key}
        className={`border-t border-line ${selectedHere ? "bg-c4/10" : ""}`}
      >
        <div className="flex min-h-[46px] items-center gap-2 px-3">
          {group === "out" ? (
            <>
              <span className="w-[13px] shrink-0" />
              <span className="min-w-0 flex-1 truncate text-c3/70">{player.name}</span>
              {!readOnly && !listedOut(player) ? (
                <button
                  type="button"
                  onClick={() => onPutBack(player)}
                  className="min-h-10 shrink-0 rounded-full border border-c3/30 px-4 font-semibold"
                >
                  Put back
                </button>
              ) : null}
            </>
          ) : (
            <>
              {readOnly ? (
                <div className="flex min-h-[46px] min-w-0 flex-1 items-center gap-2 text-left">
                  <span className="w-[13px] shrink-0 font-semibold tabular-nums text-c4">
                    {index == null ? "" : index}
                  </span>
                  <span className="flex min-w-0 flex-1 items-baseline gap-1.5">
                    <span className="truncate font-semibold">{player.name}</span>
                    <span className="shrink-0 text-[14px] text-c3/70">
                      {Math.round(value)}m{player.gtd ? " GTD" : ""}
                    </span>
                  </span>
                </div>
              ) : (
              <button
                type="button"
                aria-pressed={selectedHere}
                aria-label={player.name}
                onClick={() => onSelect(player.key)}
                className="flex min-h-[46px] min-w-0 flex-1 items-center gap-2 text-left"
              >
                <span className="w-[13px] shrink-0 font-semibold tabular-nums text-c4">
                  {index == null ? "" : index}
                </span>
                <span className="flex min-w-0 flex-1 items-baseline gap-1.5">
                  <span className="truncate font-semibold">{player.name}</span>
                  <span
                    className={`shrink-0 text-[14px] ${
                      locked.has(player.key) ? "text-c4" : "text-c3/70"
                    }`}
                  >
                    {Math.round(value)}m{player.gtd ? " GTD" : ""}
                  </span>
                </span>
              </button>
              )}
              {canSwap ? (
                <button
                  type="button"
                  aria-label={`Swap ${selected?.name} with ${player.name}`}
                  onClick={() => onSwap(player.key)}
                  className="min-h-10 shrink-0 rounded-full bg-c4 px-4 font-semibold text-c1"
                >
                  Swap
                </button>
              ) : (
                <>
                  <span className="hidden w-[26px] shrink-0 text-center text-[14px] text-c3/70 min-[720px]:block">
                    {player.position}
                  </span>
                  <span className="w-[114px] shrink-0 text-right text-[14px] tabular-nums">
                    {averagesLabel(player)}
                  </span>
                </>
              )}
            </>
          )}
        </div>
        {!readOnly && selectedHere && group !== "out" ? (
          <div className="flex flex-col gap-2 px-3 pb-3">
            <span className="text-[14px] text-c4">
              {selectedIsStarter
                ? "Pick a bench player to start instead"
                : "Pick a starter to replace"}
            </span>
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center">
                <button
                  type="button"
                  aria-label={`Fewer minutes for ${player.name}`}
                  onClick={() => onMinutes(player, value - 2)}
                  className="size-11 rounded-full bg-c1"
                >
                  −
                </button>
                <span className="w-[76px] text-center tabular-nums">
                  <span className="font-semibold">{Math.round(value)}</span> min
                </span>
                <button
                  type="button"
                  aria-label={`More minutes for ${player.name}`}
                  onClick={() => onMinutes(player, value + 2)}
                  className="size-11 rounded-full bg-c1"
                >
                  +
                </button>
              </span>
              <button
                type="button"
                onClick={() => onRuleOut(player)}
                className="min-h-10 rounded-full bg-[#5a1a22] px-4 font-semibold text-[#ffb3ba]"
              >
                Rule out
              </button>
            </div>
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <section
      aria-label={`${team.name} lineup`}
      className="min-w-0 overflow-hidden rounded-[16px] bg-c2 pb-1.5"
    >
      <div
        className={`flex items-center gap-2.5 p-3 ${slabInk(color)}`}
        style={{ background: color }}
      >
        <TeamAbbrevAvatar
          abbrev={team.abbrev}
          logoUrl={logoUrl}
          sizeClassName="size-11"
        />
        <span className="flex min-w-0 flex-col leading-tight">
          <span className="text-[14px]">{side === "away" ? "Away" : "Home"}</span>
          <h2 className="truncate font-[family-name:var(--font-ui)] text-[20px] font-semibold leading-[1.2] tracking-normal">
            {team.name}
          </h2>
        </span>
      </div>
      <div className="flex min-h-9 items-center gap-2 px-3 text-[14px] text-c3/70">
        <span className="w-[13px] shrink-0" />
        <span className="min-w-0 flex-1">Player</span>
        <span className="hidden w-[26px] shrink-0 text-center min-[720px]:block">Pos</span>
        <span className="w-[114px] shrink-0 text-right">PTS / REB / AST</span>
      </div>
      <p className="px-3 pb-1.5 pt-3.5 text-[14px] font-semibold">Starting five</p>
      {starterPlayers.map((player, index) => row(player, index + 1, "starters"))}
      <p className="px-3 pb-1.5 pt-3.5 text-[14px] font-semibold">Bench</p>
      {benchPlayers.map((player) => row(player, null, "bench"))}
      {rosterPlayers.length ? (
        <>
          <p className="px-3 pb-1.5 pt-3.5 text-[14px] font-semibold">Roster</p>
          {rosterPlayers.map((player) => row(player, null, "roster"))}
        </>
      ) : null}
      {outPlayers.length ? (
        <>
          <p className="px-3 pb-1.5 pt-3.5 text-[14px] font-semibold">Out</p>
          {outPlayers.map((player) => row(player, null, "out"))}
        </>
      ) : null}
    </section>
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
