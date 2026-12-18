# Season-log ranks

## Goal

NBA and WNBA game pages and team previews take player and team season numbers, and the league rank next to each number, from the nightly season logs. They stop calling ESPN for those stats.

## Decisions

- A rank for each stat, for every player and every team. No single overall ranking.
- The displayed number and the rank come from the same logs.
- A missing ranks file leaves the stats blank. There is no ESPN fallback.
- The nightly job writes `{league}_ranks.json` after a successful current-season log write. The page only reads that file.
- NBA and WNBA use the same file shape.
- Rank anyone with at least one game. No games-played floor.
- Rank 1 is best. Ties share a rank and the next rank skips.
- Turnovers and defensive rating rank low-to-high. Every other stat ranks high-to-low.
- Preseason games count only when that player or team has no regular-season or playoff games.
- Previous-season rows are not ranked.
- `sh_eff`, `sc_eff`, `ppep`, and `rtg` leave the roster response and the team-preview table.
- Plus-minus is the average of `PLUS_MINUS` from the player logs, shown with a sign and one decimal.
- Roster name, jersey, position, headshot, and ESPN player id stay on ESPN. stats.nba.com ids and ESPN ids are not the same, so stats join by player name.

## Ranks file

Path: `data/cache/season_logs/{league}_ranks.json`, beside the log file the job just wrote. The write is atomic. The directory is the process working directory plus `data/cache/season_logs/`, same as the log files. The API on this machine runs from `backend/`, so the job has to be run from `backend/` for that server to see the file.

```json
{
  "version": 1,
  "season": "2026-27",
  "source_fetched_at": 1797543688.05,
  "teams": {
    "GSW": {
      "gp": 30,
      "pts": "118.2",
      "pts_rank": 4
    }
  },
  "players": {
    "cooper flagg": {
      "player_id": "1642843",
      "name": "Cooper Flagg",
      "team": "DAL",
      "gp": 28,
      "pts": "19.4",
      "pts_rank": 22
    }
  }
}
```

`source_fetched_at` and `season` are copied from the current-season log file. Team keys are the canonical abbreviation (`GSW`, not `GS`). Player keys are `match_player_key`. `player_id` is the stats.nba.com id. `team` is that player's canonical abbreviation.

Team fields are the counting stats and the advanced stats the game page already shows: `pts`, `fg_pct`, `fg3_pct`, `ft_pct`, `reb`, `ast`, `stl`, `blk`, `to`, `efg_pct`, `ts_pct`, `ast_pct`, `ast_to`, `oreb_pct`, `dreb_pct`, `reb_pct`, `tov_pct`, `off_rtg`, `def_rtg`, `net_rtg`, `pace`, `pie`. Each has a matching `_rank` when the value is present.

Player fields are `gp`, `min`, `pts`, `reb`, `ast`, `stl`, `blk`, `to`, `fg_pct`, `fg3_pct`, `ft_pct`, `plus_minus`, and the advanced fields the roster already shows except `rtg`: `usg_pct`, `efg_pct`, `ts_pct`, `ast_pct`, `ast_to`, `oreb_pct`, `dreb_pct`, `reb_pct`, `tov_pct`, `off_rtg`, `def_rtg`, `net_rtg`, `pie`. Counting and advanced fields each have a `_rank`. `gp` is an integer. The others are display strings.

Counting averages use one decimal. Percentages use one decimal and are already on a 0–100 scale. Plus-minus uses a leading `+` when positive.

## How a row is computed

Counting stats come from `player_base` and `team_base` in `{league}.json`. Advanced stats come from `player_adv` and `team_adv`, using the possession-weighted means the page uses today.

- Games are distinct `GAME_ID` values.
- Per-game stats are the sum divided by games.
- Shooting percentages are total makes divided by total attempts. A row with no attempts has no percentage and no rank for that stat.
- Minutes are total `MIN` divided by games.
- Plus-minus is total `PLUS_MINUS` divided by games. Players only.
- A stat that is missing on every game is omitted, and so is its rank.

The job writes the ranks file only after the current-season log file is replaced. It builds the ranks from the rows it just wrote. A failed log pull leaves both the old log file and the old ranks file. A ranks write that fails logs a warning, leaves the previous ranks file, and makes the job exit non-zero. The new log file stays.

`python -m app.jobs.build_season_ranks [--league nba|wnba|all]` rebuilds the ranks file from the logs already on disk and does not call stats.nba.com. A missing log file leaves the ranks file in place and exits non-zero. The nightly job calls the same function.

## What the pages do

Both leagues.

The game page, for a scheduled game, no longer requests ESPN team season stats. It fills the away and home season block from the ranks file, looked up by canonical abbreviation. Advanced numbers come from that file, not from a second pass over the logs.

The PPG, RPG, and APG cards take the average and the league rank from the ranks file. The card is the better of the two teams' leaders for that stat. The higher average wins, and the away player wins a tie. The ESPN player id and the headshot still come from the game summary when the name matches. The summary request stays, because it is the game itself. A player with no ranks row does not get a card.

The team preview still loads the ESPN roster. It no longer requests ESPN player season stats. It overlays averages, ranks, and advanced stats from the ranks file by player name. The preview's PPG, RPG, APG, BPG, and SPG cards are the best player on that roster in the ranks file. `sh_eff`, `sc_eff`, `ppep`, and `rtg` are removed from the response models, the preview tables, the frontend row types, and the tests that still send them.

A missing, unreadable, or wrong-version ranks file behaves like an empty file. The reader keeps an in-memory copy until the file's modification time changes. An unknown league raises `ValueError`.

## Tests

- Makes divided by attempts, not the average of game percentages.
- Per-game averages are totals divided by distinct games.
- Preseason is ignored when a competitive game exists, and used when it does not.
- Turnovers and defensive rating rank in the opposite direction from points.
- A tie shares a rank and leaves a gap.
- A player with no attempts has no shooting percentage and no shooting rank.
- The nightly job writes ranks after a successful log write, and a failed log pull leaves the ranks file bytes unchanged.
- The rebuild command does not call the fetch function.
- A missing ranks file leaves season stats empty and does not call ESPN for them.
- A roster row picks up stats by name.
- A leader card uses the higher average and that player's league rank.
- The four removed fields are absent from the roster response.

## Out of scope

- A composite player or team ranking.
- A games-played minimum.
- MLB.
- A new rankings page.
- Changing `match_player_key`.
- Ranking previous-season rows.
