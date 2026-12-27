import type { components } from "./api.schema";

type Schemas = components["schemas"];

export type ApiGameStatus = Schemas["WnbaGame"]["status"];
export type ApiWnbaTeam = Schemas["WnbaTeam"];
export type ApiWnbaGame = Schemas["WnbaGame"];
export type ApiGameDetailTeam = Schemas["GameDetailTeam"];
export type ApiGameDetailShot = Schemas["GameDetailShot"];
export type ApiGameDetailPlay = Schemas["GameDetailPlay"];
export type ApiGameDetailLatestPlay = Schemas["GameDetailLatestPlay"];
export type ApiGameDetailWinProbabilityPoint =
  Schemas["GameDetailWinProbabilityPoint"];
export type ApiGameDetailTeamStat = Schemas["GameDetailTeamStat"];
export type ApiGameDetailWinProbability = Schemas["GameDetailWinProbability"];
export type ApiGameDetailMatchupPrediction =
  Schemas["GameDetailMatchupPrediction"];
export type ApiGameDetailStarter = Schemas["GameDetailStarter"];
export type ApiGameDetailProjectedStarters =
  Schemas["GameDetailProjectedStarters"];
export type ApiGameDetailSeasonLeader = Schemas["GameDetailSeasonLeader"];
export type ApiGameDetailSeasonLeaders = Schemas["GameDetailSeasonLeaders"];
export type ApiGameDetailInjury = Schemas["GameDetailInjury"];
export type ApiGameDetailInjuries = Schemas["GameDetailInjuries"];
export type ApiGameDetailBoxScorePlayer = Schemas["GameDetailBoxScorePlayer"];
export type ApiGameDetailBoxScore = Schemas["GameDetailBoxScore"];
export type ApiWnbaGameDetail = Schemas["WnbaGameDetail"];
export type ApiNbaGameDetail = Schemas["NbaGameDetail"];
export type ApiNbaPlayerProfile = Schemas["PlayerProfileResponse"];
export type ApiNflPlayerProfile = Schemas["NflPlayerProfileResponse"];
export type ApiNflGameDetail = Schemas["NflGameDetail"];
export type WnbaScoreboardResponse = Schemas["WnbaScoreboardResponse"];
export type NbaScoreboardResponse = Schemas["NbaScoreboardResponse"];

export type ApiWnbaOddsGame = Schemas["WnbaOddsGame"];
export type ApiWnbaOddsResponse = Schemas["WnbaOddsResponse"];
export type ApiNbaOddsGame = ApiWnbaOddsGame;
export type ApiNbaOddsResponse = ApiWnbaOddsResponse;
export type ApiNbaOddsLinesResponse = Schemas["NbaOddsLinesResponse"];
export type ApiNbaOddsLinesBook = Schemas["NbaOddsLinesBook"];

export type ApiWnbaPropBookQuote = Schemas["WnbaPropBookQuote"];
export type ApiWnbaPropBookMainQuote = Schemas["WnbaPropBookMainQuote"];
export type ApiWnbaPropDfs = Schemas["WnbaPropDfs"];
export type ApiWnbaPropRow = Schemas["WnbaPropRow"];
export type ApiWnbaPropBoardBookChip = Schemas["WnbaPropBoardBookChip"];
export type ApiWnbaPropBoardRow = Schemas["WnbaPropBoardRow"];
export type ApiWnbaPropBoardResponse = Schemas["WnbaPropBoardResponse"];
export type ApiWnbaGamePropsResponse = Schemas["WnbaGamePropsResponse"];
export type ApiNbaPropBoardBookChip = Schemas["NbaPropBoardBookChip"];
export type ApiNbaPropBoardRow = Schemas["NbaPropBoardRow"];
export type ApiNbaPropBoardResponse = Schemas["NbaPropBoardResponse"];
export type ApiPropBoardRow = ApiNbaPropBoardRow;

export type ApiWnbaTeamPreviewResponse = Schemas["WnbaTeamPreviewResponse"];
export type ApiNbaTeamPreviewResponse = Schemas["NbaTeamPreviewResponse"];
export type ApiNflTeamPreviewResponse = Schemas["NflTeamPreviewResponse"];
export type ApiNflOddsResponse = Schemas["WnbaOddsResponse"];
export type ApiNflKalshiPrediction = Schemas["NflKalshiPrediction"];
export type ApiNbaKalshiPrediction = Schemas["NbaKalshiPrediction"];
export type ApiWnbaKalshiPrediction = Schemas["WnbaKalshiPrediction"];
export type ApiMlbKalshiPrediction = Schemas["MlbKalshiPrediction"];

export type WnbaTeamPreviewParams = {
  espnEventId: string;
  side: "away" | "home";
};

export type NbaTeamPreviewParams = WnbaTeamPreviewParams;
export type NflTeamPreviewParams = WnbaTeamPreviewParams;

export type WnbaGamePropsParams = {
  espnEventId: string;
  app: "prizepicks" | "underdog";
};

export type ApiMlbTeam = Schemas["MlbTeam"];
export type ApiMlbGame = Schemas["MlbGame"];
export type MlbScoreboardResponse = Schemas["MlbScoreboardResponse"];
export type NflScoreboardResponse = Schemas["NflScoreboardResponse"];
export type NflScoreboardDatesResponse = Schemas["NflScoreboardDatesResponse"];
export type ApiMlbOddsGame = Schemas["MlbOddsGame"];
export type ApiMlbOddsResponse = Schemas["MlbOddsResponse"];
export type ApiMlbGameDetail = Schemas["MlbGameDetail"];
export type ApiMlbLineupsResponse = Schemas["MlbLineupsResponse"];
export type ApiMlbLineupGame = Schemas["MlbLineupGame"];
export type ApiMlbLineupSide = Schemas["MlbLineupSide"];
export type ApiMlbLineupBatter = Schemas["MlbLineupBatter"];
export type ApiMlbLineupPitcher = Schemas["MlbLineupPitcher"];
export type ApiMlbLineupMatchupResponse = Schemas["MlbLineupMatchupResponse"];
export type ApiMlbPropBookQuote = Schemas["MlbPropBookQuote"];
export type ApiMlbPropBooks = Schemas["MlbPropBooks"];
export type ApiMlbPropBookMainQuote = Schemas["MlbPropBookMainQuote"];
export type ApiMlbPropBooksMain = Schemas["MlbPropBooksMain"];
export type ApiMlbPropDfs = Schemas["MlbPropDfs"];
export type ApiMlbPropRow = Schemas["MlbPropRow"];
export type ApiMlbPropBoardBookChip = Schemas["MlbPropBoardBookChip"];
export type ApiMlbPropBoardRow = Schemas["MlbPropBoardRow"];
export type ApiMlbPropBoardResponse = Schemas["MlbPropBoardResponse"];
export type ApiMlbGamePropsResponse = Schemas["MlbGamePropsResponse"];
export type ApiMlbTeamPreviewResponse = Schemas["MlbTeamPreviewResponse"];

export type MlbGamePropsParams = {
  gamePk: string;
  app: "prizepicks" | "underdog";
};

export type MlbTeamPreviewParams = {
  gamePk: string;
  side: "away" | "home";
};

/** Shared shape for matchup odds merge (WNBA + MLB). */
export type ApiMatchupOddsGame = ApiWnbaOddsGame | ApiMlbOddsGame;

/**
 * Origin of the statvista API, without a trailing slash.
 *
 * Empty in local dev, where Vite's `/api` proxy forwards to the backend. Static
 * hosts (GitHub Pages and friends) have no proxy, so their builds must set
 * `VITE_API_BASE_URL` to the live API origin or every request 404s.
 */
const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export async function fetchWnbaScoreboard(): Promise<WnbaScoreboardResponse> {
  const res = await fetch(`${API_BASE}/api/wnba/scoreboard/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchWnbaScoreboardByDate(
  dateEt: string,
): Promise<WnbaScoreboardResponse> {
  const res = await fetch(
    `${API_BASE}/api/wnba/scoreboard?date=${encodeURIComponent(dateEt)}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNbaScoreboard(): Promise<NbaScoreboardResponse> {
  const res = await fetch(`${API_BASE}/api/nba/scoreboard/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNbaScoreboardByDate(
  dateEt: string,
): Promise<NbaScoreboardResponse> {
  const res = await fetch(
    `${API_BASE}/api/nba/scoreboard?date=${encodeURIComponent(dateEt)}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchGameDetail(
  espnEventId: string,
): Promise<ApiWnbaGameDetail> {
  const res = await fetch(`${API_BASE}/api/wnba/games/${espnEventId}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Game detail request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNbaPlayerProfile(
  playerSlug: string,
): Promise<ApiNbaPlayerProfile> {
  const res = await fetch(
    `${API_BASE}/api/nba/players/${encodeURIComponent(playerSlug)}/profile`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    const error = new Error(`NBA player profile request failed: ${res.status}`);
    (error as Error & { status: number }).status = res.status;
    throw error;
  }
  return res.json();
}

export async function fetchNflPlayerProfile(
  playerSlug: string,
): Promise<ApiNflPlayerProfile> {
  const res = await fetch(
    `${API_BASE}/api/nfl/players/${encodeURIComponent(playerSlug)}/profile`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    const error = new Error(`NFL player profile request failed: ${res.status}`);
    (error as Error & { status: number }).status = res.status;
    throw error;
  }
  return res.json();
}

export async function fetchNbaGameDetail(
  espnEventId: string,
): Promise<ApiNbaGameDetail> {
  const res = await fetch(
    `${API_BASE}/api/nba/games/${encodeURIComponent(espnEventId)}`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`NBA game detail request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchWnbaOdds(): Promise<ApiWnbaOddsResponse> {
  const res = await fetch(`${API_BASE}/api/wnba/odds/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Odds request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNbaOdds(): Promise<ApiNbaOddsResponse> {
  const res = await fetch(`${API_BASE}/api/nba/odds/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`NBA odds request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNbaGameLines({
  date,
  away,
  home,
}: {
  date: string;
  away: string;
  home: string;
}): Promise<ApiNbaOddsLinesResponse> {
  const qs = new URLSearchParams({ date, away, home });
  const res = await fetch(`${API_BASE}/api/nba/odds/lines?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`NBA odds lines request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchWnbaPropBoard(
  book = "prizepicks",
): Promise<ApiWnbaPropBoardResponse> {
  const qs = new URLSearchParams({ book });
  const res = await fetch(`${API_BASE}/api/wnba/props/board?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`WNBA prop board request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflPropBoard(
  book = "prizepicks",
): Promise<ApiNbaPropBoardResponse> {
  const qs = new URLSearchParams({ book });
  const res = await fetch(`${API_BASE}/api/nfl/props/board?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`NFL prop board request failed: ${res.status}`);
  }
  return res.json();
}

export type ApiSimulationEngine = {
  mode: string;
  is_placeholder: boolean;
  supports_score_target: boolean;
  uses_market_lines?: boolean;
  runs?: number;
  data_date?: string | null;
  data_stale?: boolean;
  custom_runs?: boolean;
  game_bets?: boolean;
};

export type ApiSimulationPlayer = {
  key: string;
  name: string;
  position: string | null;
  starter: boolean;
  gtd: boolean;
  injury_status: string | null;
  default_minutes: number;
  in_rotation: boolean;
  pts?: number | null;
  reb?: number | null;
  ast?: number | null;
};

export type ApiSimulationSetup = {
  espn_event_id: string;
  status: string;
  start_time_et: string | null;
  game_date: string | null;
  away: { abbrev: string; name: string; players: ApiSimulationPlayer[] };
  home: { abbrev: string; name: string; players: ApiSimulationPlayer[] };
  market_margin: number | null;
  market_total: number | null;
  books: string[];
  engine: ApiSimulationEngine;
};

export type ApiSimulationRun = {
  run_id: string;
  runs: number;
  as_of: string;
  engine: ApiSimulationEngine;
  setup: {
    event_id: string;
    minutes: Record<string, number>;
    score: { home_margin: number; total: number } | null;
    score_mode?: "vegas" | "model" | "custom" | null;
    starters?: { away: string[]; home: string[] };
  };
  score_mode?: "vegas" | "model" | "custom" | null;
  away_score: number;
  home_score: number;
  away_score_p10?: number | null;
  away_score_p90?: number | null;
  home_score_p10?: number | null;
  home_score_p90?: number | null;
  away_win_pct: number;
  home_win_pct: number;
  home_margin: number;
  total: number;
  cover_pct: number | null;
  over_pct: number | null;
  market_margin: number | null;
  market_total: number | null;
  margin_hist: { start: number; end: number; count: number }[];
  total_hist: { start: number; end: number; count: number }[];
  box_score: {
    key: string;
    name: string;
    team: "away" | "home";
    minutes: number;
    pts: number;
    reb: number;
    ast: number;
    threes: number;
    pts_p10: number;
    pts_p90: number;
  }[];
  lineup_changed: boolean;
  odds_as_of: string | null;
  data_date?: string | null;
  data_stale?: boolean;
  unmatched?: string[];
  updating?: boolean;
  actual_away_score?: number | null;
  actual_home_score?: number | null;
  close_margin?: number | null;
  close_total?: number | null;
};

export type ApiSimulationBet = {
  kind: string;
  market: string;
  bet: string;
  player_key: string | null;
  player_name: string | null;
  stat: string | null;
  side: string;
  line: number;
  book: string;
  american: number;
  ev: number;
  /** 95% margin on EV from the number of simulated games. */
  ev_error?: number;
  simulated: number;
  implied: number;
  best_price: { book: string; american: number };
};

export type ApiSimulationBets = {
  run_id: string;
  book: string;
  as_of: string | null;
  stale: boolean;
  stale_message: string | null;
  props_unavailable: boolean;
  props_message: string | null;
  lineup_changed: boolean;
  score_targeted: boolean;
  updating?: boolean;
  bets: ApiSimulationBet[];
};

export type ApiSimulationListedGame = {
  id: string;
  espn_event_id: string;
  start_time_et: string;
  game_date: string;
  status?: string;
  away: { abbrev: string; name: string; logo_url: string | null };
  home: { abbrev: string; name: string; logo_url: string | null };
  away_score?: number | null;
  home_score?: number | null;
  model_away_score?: number | null;
  model_home_score?: number | null;
  close_margin?: number | null;
  close_total?: number | null;
  pregame_saved?: boolean;
};

export type ApiSimulationGames = {
  date: string | null;
  games: ApiSimulationListedGame[];
};

export type ApiSimulationGame = {
  run_id: string;
  n: number;
  away_score: number;
  home_score: number;
  players: {
    key: string;
    name: string;
    team: "away" | "home";
    minutes: number;
    points: number;
    rebounds: number;
    assists: number;
    threes: number;
  }[];
};

async function readApi<T>(res: Response, label: string): Promise<T> {
  if (!res.ok) {
    const error = new Error(`${label} failed: ${res.status}`) as Error & {
      status: number;
    };
    error.status = res.status;
    throw error;
  }
  return res.json();
}

export async function fetchNbaSimulationGames(): Promise<ApiSimulationGames> {
  const res = await fetch(`${API_BASE}/api/nba/simulations/games`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  return readApi(res, "Simulation games");
}

export async function fetchNbaSimulationSetup(
  espnEventId: string,
): Promise<ApiSimulationSetup> {
  const res = await fetch(
    `${API_BASE}/api/nba/simulations/${encodeURIComponent(espnEventId)}/setup`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  return readApi(res, "Simulation setup");
}

/** The finished default run, or null when nobody has run this game yet. */
export async function fetchNbaSimulationReady(
  espnEventId: string,
): Promise<ApiSimulationRun | null> {
  const res = await fetch(
    `${API_BASE}/api/nba/simulations/${encodeURIComponent(espnEventId)}/ready`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  return readApi(res, "Ready simulation");
}

export async function postNbaSimulation(
  espnEventId: string,
  body: {
    minutes: Record<string, number>;
    score: { home_margin: number; total: number } | null;
    score_mode?: "vegas" | "model" | "custom" | null;
    starters?: { away?: string[]; home?: string[] } | null;
  },
): Promise<ApiSimulationRun> {
  const res = await fetch(
    `${API_BASE}/api/nba/simulations/${encodeURIComponent(espnEventId)}`,
    {
      method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      cache: "no-store",
      body: JSON.stringify(body),
    },
  );
  return readApi(res, "Simulation run");
}

export async function fetchNbaSimulationBets(
  runId: string,
  book: string,
): Promise<ApiSimulationBets> {
  const res = await fetch(
    `${API_BASE}/api/nba/simulations/runs/${encodeURIComponent(runId)}/bets?book=${encodeURIComponent(book)}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  return readApi(res, "Simulation bets");
}

export async function fetchNbaSimulationGame(
  runId: string,
  n: number,
): Promise<ApiSimulationGame> {
  const res = await fetch(
    `${API_BASE}/api/nba/simulations/runs/${encodeURIComponent(runId)}/games/${n}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  return readApi(res, "Simulation game");
}

export async function fetchNbaPropBoard(
  book = "prizepicks",
  gameId?: string,
): Promise<ApiNbaPropBoardResponse> {
  const qs = new URLSearchParams({ book });
  if (gameId) qs.set("game_id", gameId);
  const res = await fetch(`${API_BASE}/api/nba/props/board?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`NBA prop board request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchWnbaGameProps({
  espnEventId,
  app,
}: WnbaGamePropsParams): Promise<ApiWnbaGamePropsResponse> {
  const qs = new URLSearchParams({ app });
  const res = await fetch(
    `${API_BASE}/api/wnba/props/game/${encodeURIComponent(espnEventId)}?${qs}`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`WNBA game props request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchWnbaTeamPreview({
  espnEventId,
  side,
}: WnbaTeamPreviewParams): Promise<ApiWnbaTeamPreviewResponse> {
  const qs = new URLSearchParams({ side });
  const res = await fetch(
    `${API_BASE}/api/wnba/games/${encodeURIComponent(espnEventId)}/team-preview?${qs}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`WNBA team preview request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNbaTeamPreview({
  espnEventId,
  side,
}: NbaTeamPreviewParams): Promise<ApiNbaTeamPreviewResponse> {
  const qs = new URLSearchParams({ side });
  const res = await fetch(
    `${API_BASE}/api/nba/games/${encodeURIComponent(espnEventId)}/team-preview?${qs}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`NBA team preview request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbScoreboard(): Promise<MlbScoreboardResponse> {
  const res = await fetch(`${API_BASE}/api/mlb/scoreboard/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`MLB scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbScoreboardByDate(
  dateEt: string,
): Promise<MlbScoreboardResponse> {
  const res = await fetch(
    `${API_BASE}/api/mlb/scoreboard?date=${encodeURIComponent(dateEt)}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`MLB scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbGameLines({
  date,
  away,
  home,
}: {
  date: string;
  away: string;
  home: string;
}): Promise<ApiNbaOddsLinesResponse> {
  const qs = new URLSearchParams({ date, away, home });
  const res = await fetch(`${API_BASE}/api/mlb/odds/lines?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`MLB odds lines request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflGameLines({
  date,
  away,
  home,
}: {
  date: string;
  away: string;
  home: string;
}): Promise<ApiNbaOddsLinesResponse> {
  const qs = new URLSearchParams({ date, away, home });
  const res = await fetch(`${API_BASE}/api/nfl/odds/lines?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`NFL odds lines request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflOdds(): Promise<ApiNflOddsResponse> {
  const res = await fetch(`${API_BASE}/api/nfl/odds/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`NFL odds request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflTeamPreview({
  espnEventId,
  side,
}: NflTeamPreviewParams): Promise<ApiNflTeamPreviewResponse> {
  const qs = new URLSearchParams({ side });
  const res = await fetch(
    `${API_BASE}/api/nfl/games/${encodeURIComponent(espnEventId)}/team-preview?${qs}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`NFL team preview request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNbaKalshiPrediction(
  espnEventId: string,
): Promise<ApiNbaKalshiPrediction> {
  const res = await fetch(
    `${API_BASE}/api/nba/games/${encodeURIComponent(espnEventId)}/kalshi-prediction`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`NBA Kalshi prediction request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchWnbaKalshiPrediction(
  espnEventId: string,
): Promise<ApiWnbaKalshiPrediction> {
  const res = await fetch(
    `${API_BASE}/api/wnba/games/${encodeURIComponent(espnEventId)}/kalshi-prediction`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`WNBA Kalshi prediction request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbKalshiPrediction(
  gamePk: string,
): Promise<ApiMlbKalshiPrediction> {
  const res = await fetch(
    `${API_BASE}/api/mlb/games/${encodeURIComponent(gamePk)}/kalshi-prediction`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`MLB Kalshi prediction request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflKalshiPrediction(
  espnEventId: string,
): Promise<ApiNflKalshiPrediction> {
  const res = await fetch(
    `${API_BASE}/api/nfl/games/${encodeURIComponent(espnEventId)}/kalshi-prediction`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`NFL Kalshi prediction request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflGameDetail(
  espnEventId: string,
): Promise<ApiNflGameDetail> {
  const res = await fetch(
    `${API_BASE}/api/nfl/games/${encodeURIComponent(espnEventId)}`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`NFL game detail request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflScoreboard(): Promise<NflScoreboardResponse> {
  const res = await fetch(`${API_BASE}/api/nfl/scoreboard/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflScoreboardByDate(
  dateEt: string,
): Promise<NflScoreboardResponse> {
  const res = await fetch(
    `${API_BASE}/api/nfl/scoreboard?date=${encodeURIComponent(dateEt)}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflScoreboardDates(): Promise<NflScoreboardDatesResponse> {
  const res = await fetch(`${API_BASE}/api/nfl/scoreboard/dates`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Scoreboard dates request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbOdds(): Promise<ApiMlbOddsResponse> {
  const res = await fetch(`${API_BASE}/api/mlb/odds/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`MLB odds request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbPropBoard(
  book = "prizepicks",
): Promise<ApiMlbPropBoardResponse> {
  const qs = new URLSearchParams({ book });
  const res = await fetch(`${API_BASE}/api/mlb/props/board?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`MLB prop board request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbGameProps({
  gamePk,
  app,
}: MlbGamePropsParams): Promise<ApiMlbGamePropsResponse> {
  const qs = new URLSearchParams({ app });
  const res = await fetch(
    `${API_BASE}/api/mlb/props/game/${encodeURIComponent(gamePk)}?${qs}`,
    {
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`MLB game props request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbTeamPreview({
  gamePk,
  side,
}: MlbTeamPreviewParams): Promise<ApiMlbTeamPreviewResponse> {
  const qs = new URLSearchParams({ side });
  const res = await fetch(
    `${API_BASE}/api/mlb/games/${encodeURIComponent(gamePk)}/team-preview?${qs}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`MLB team preview request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbGameDetail(
  gamePk: string,
): Promise<ApiMlbGameDetail> {
  const res = await fetch(`${API_BASE}/api/mlb/games/${gamePk}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`MLB game detail request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbLineups(
  dateEt: string,
): Promise<ApiMlbLineupsResponse> {
  const res = await fetch(
    `${API_BASE}/api/mlb/lineups?date=${encodeURIComponent(dateEt)}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`MLB lineups request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchMlbLineupMatchup(
  dateEt: string,
  away: string,
  home: string,
): Promise<ApiMlbLineupMatchupResponse> {
  const qs = new URLSearchParams({
    date: dateEt,
    away,
    home,
  });
  const res = await fetch(`${API_BASE}/api/mlb/lineups/matchup?${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`MLB lineup matchup request failed: ${res.status}`);
  }
  return res.json();
}
