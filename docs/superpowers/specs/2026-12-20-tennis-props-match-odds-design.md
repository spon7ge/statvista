# Tennis props: moneyline and game odds

## Goal

The tennis props board shows match odds for each player: moneyline, games spread, total games, and games won. Tennis is a singles sport, so the player is the competitor. The board stops using aces, double faults, break points, tie breaks, sets, and fantasy score.

## Decisions

- Keep `/tennis/prop_picks` and the existing book chips.
- Default book is DraftKings. A missing `book` query param means DraftKings.
- Markets on the board: `moneyline`, `games_spread`, `total_games`, `games_won`.
- One moneyline row per player, side `win`, line column `ML`.
- One games-spread row per player, side `cover`, line is that player's handicap.
- Total games and games won keep over/under rows.
- PrizePicks `Total Games` and Underdog `games_played` map to `total_games`.
- PrizePicks `Total Games Won` maps to `games_won`.
- Set spread, total sets, sets won, aces, double faults, break points, tie breaks, and fantasy score stay off the board. Scrapers may keep writing those markets.
- Hit rates use Tennis My Life match logs. A push is not a hit.
- Tennis ingest is enabled so the board can read game and prop quotes from the odds API.
- DraftKings, FanDuel, PrizePicks, and Underdog tennis scrapers publish game lines after each scrape.
- Snapshot files still write when ingest fails.
- A book with no tennis quotes contributes no chips.

## Current gap

Tennis scrapers already write two snapshots per book: player props, and match lines. Recent match-line files hold moneylines, games spreads, and totals. The props board reads prop quotes only, keeps player-stat keys, and drops moneyline. Ingest also skips tennis, and DraftKings/FanDuel tennis runs publish props without team lines.

## Row model

Each row is one player and one market.

| Market | Label | Side | Line |
|---|---|---|---|
| Moneyline | Moneyline | win | none; UI shows `ML` |
| Games spread | Games -3.5 / Games +3.5 | cover | player handicap |
| Total games | Over 22.5 Total Games | over / under | match total |
| Games won | Over 12.5 Games Won | over / under | player games won |

The opponent name stays on the row. Headshots stay on ESPN tennis portraits.

Tennis uses its own board schema so NBA `over` / `under` rows stay unchanged. Tennis sides are `win`, `cover`, `over`, and `under`. Moneyline `line` is null.

Clustering matches the same player, market, and line across books. Total-games quotes from a match total attach to both players in that match. Book chips still show each book's American price for that side.

## Data flow

1. Scraper writes props and team snapshots, same as today.
2. With `ODDS_INGEST_ENABLED` on, ingest accepts `league=tennis`.
3. Each tennis book publishes:
   - game quotes: moneyline, spread, total
   - prop quotes: games won, plus PrizePicks/Underdog total-games props
4. `GET /api/tennis/props/board?book=draftkings` loads those quotes, builds rows, and attaches hit rates.
5. Started matches drop off with the existing pregame filter.

Pinnacle, ProphetX, Novig, and Kalshi already attempt team-line publish. DraftKings and FanDuel tennis runs will publish the team snapshot as game quotes. PrizePicks and Underdog will publish tennis game lines when those files contain any.

The board reads the odds API. It does not read parquet files.

## Hit rates

Windows stay L5, L10, L15 for the current season, plus H2H against the upcoming opponent.

- Moneyline win: the player won the match.
- Games spread cover: `(player games - opponent games) + handicap > 0`.
- Total games: match games played vs the total, over or under.
- Games won: player games won vs the line, over or under.

A missing log value leaves that window blank. If logs cannot load, the board still returns odds and sets `gamelogs_unavailable`.

Match logs gain a win flag and opponent games so moneyline and spread can be scored. Games won and games played are already stored.

## UI

The tennis page keeps the current props layout. Filters:

- Market: Moneyline, Games Spread, Total Games, Games Won
- Side: Win, Cover, Over, Under
- Book, matchup, book count, and hit-rate window stay

The line cell shows `ML`, the handicap, or the over/under number. Odds, implied probability, and last-10 form stay on the row. Form bars for moneyline use win/loss. Form bars for spread use cover/miss.

## Errors

- Unknown `book` stays HTTP 422.
- Odds API failure returns an empty board, same as other file-backed boards that read quotes.
- Ingest skip or ingest error is logged. The scrape still exits on snapshot write success or failure, same as today.
- Empty tennis books stay empty. The page shows the existing empty/error states.

## Testing

Write tests first.

- Ingest accepts tennis and still rejects unknown leagues.
- DraftKings and FanDuel tennis publish paths include game lines.
- Canonical tennis keys keep moneyline, games spread, total games, and games won, and drop aces and set markets.
- Board assembly anchors on DraftKings, builds win/cover/over/under rows, and ignores unused stats.
- Hit rates score win, cover, total games, and games won, and treat a push as a miss.
- Route default book is DraftKings.
- Frontend default book, query key, and prefetch use DraftKings.
- After implementation, open `/tennis/prop_picks` and confirm moneyline and game markets render for DraftKings.

## Out of scope

- Doubles-specific board layout
- Set markets
- A separate tennis matchups page
- Changing NBA, NFL, MLB, or WNBA props
- Bovada tennis scraper
