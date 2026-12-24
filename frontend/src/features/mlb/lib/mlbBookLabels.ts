export const MLB_BOOK_LABELS: Record<string, string> = {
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
  betrivers: "BetRivers",
  thescore: "theScore Bet",
  fliff: "Fliff",
  bet365: "bet365",
  pinnacle: "Pinnacle",
  prizepicks: "PrizePicks",
  underdog: "Underdog",
};

export function bookDisplayName(book: string): string {
  return MLB_BOOK_LABELS[book] ?? book;
}
