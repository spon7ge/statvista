export const WNBA_BOOK_LABELS: Record<string, string> = {
  prophetx: "ProphetX",
  novig: "Novig",
  draftkings: "DraftKings",
  fanduel: "FanDuel",
  betmgm: "BetMGM",
  caesars: "Caesars",
  kalshi: "Kalshi",
  polymarket: "Polymarket",
  bovada: "Bovada",
  hardrock: "Hard Rock Bet",
  fanatics: "Fanatics",
  fliff: "Fliff",
  thescore: "theScore Bet",
  bet365: "bet365",
  pinnacle: "Pinnacle",
  prizepicks: "PrizePicks",
  underdog: "Underdog",
  betrivers: "BetRivers",
};

export function bookDisplayName(book: string): string {
  return WNBA_BOOK_LABELS[book] ?? book;
}
