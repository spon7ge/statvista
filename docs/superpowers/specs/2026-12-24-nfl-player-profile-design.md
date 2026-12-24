# NFL player profile

## Goal

Add an NFL player profile page that follows the NBA player profile: same header, Overview / Stats / Splits tabs, bio, season and career cards, props, latest game, last five games, and name links from game pages and the props board. Stats are position-aware. Season, last five, and splits come from the weekly nflverse cache. Bio, headshot, and career come from ESPN.

## Decisions

- Route is `/nfl/players/:playerSlug`. The API is `GET /api/nfl/players/{player_slug}/profile`.
- The page copies the NBA profile chrome: back link, team-colored header, three tabs, and the two-column overview. NBA, WNBA, and MLB pages stay unchanged.
- Slugs use the same rule as NBA: accents off, punctuation collapsed, `Ja'Marr Chase` → `jamarr-chase`. A slug is built from a name, never the other way around.
- Lookup uses nflverse names from the weekly cache plus a new ESPN NFL roster index across all 32 teams. Exact slug wins. Name variants are used only when they point at one player. Two players with the same slug is a miss.
- nflverse `player_id` joins to ESPN through the cached roster `espn_id` → `gsis_id` map already used by team preview.
- Game logs, last five, season averages, and splits come from cached `player_week`. Stats-tab season totals for this season and last season come from cached `player_reg` and `player_post`. The page never downloads nflverse.
- Bio, headshot, older Stats-tab seasons, and career totals come from ESPN athlete endpoints. Career averages come from ESPN career totals, not from averaging season averages.
- Next game comes from the NFL scoreboard, today first, then up to 10 days ahead.
- The props card uses the existing NFL prop board, filtered to that player. Started games are dropped, same as NBA.
- Position picks the stat set. Dual-threat extras appear only when that card's sample has the extra counting stat above zero.
- Days Rest is omitted. NFL rest is mostly the weekly schedule.
- Leader cards keep showing last name. The payload adds the full `name` so the link slug can be built. Top performers already have the box-score full name.
- Unknown slug returns 404 `Player not found`. ESPN down with no cache match returns 502 `Player is temporarily unavailable`. A missing weekly cache is not a 502 by itself.
- A successful profile uses the same `Cache-Control` as the NBA profile route: `private, max-age=300`.

## Current gap

NBA has `/nba/players/:playerSlug` and `GET /api/nba/players/{player_slug}/profile`. NFL names on the box score, leaders, team preview, projected starters, injury report, and props board are plain text. There is no NFL player-profile API or page. NFL already has ESPN per-team rosters, a weekly nflverse cache, and an NFL prop board.

## Layout

Back goes to `/nfl/matchups`. If history length is greater than 1, Back uses history, same as NBA.

Header: headshot, name, team chip, next game (`vs` / `@` opponent nickname), and a live dot when that game is `live` or `halftime`. Team color and ink follow existing NFL team colors. Missing headshot shows the first letter of the name.

Tabs: Overview, Stats, Splits. Overview is the default. `?tab=stats` and `?tab=splits` open those tabs. Tab changes replace the query string.

Overview left column:

- Bio: position, number, age and birth date, height, weight, experience (`Rookie`, `1 year`, `N years`)
- Current regular-season card, titled `{season} Regular Season`, for example `2026 Regular Season`
- Career regular-season card
- Props card with the NBA bookmaker menu. Hidden when that player has no upcoming lines. Default book is PrizePicks.

Overview right column:

- Latest Performance from the newest cached played game, including playoffs
- Last 5 Games, newest first, including playoffs

Stats tab: one row per season. Current and previous season rows come from the cache. Older seasons come from ESPN when ESPN provides them. If ESPN has no older seasons, the table shows the cache seasons only. Columns follow the player's position set.

Splits tab: current regular season only. Groups: Overall, Location (Home / Road), Result (Wins / Losses), Month, Conference (AFC / NFC), Division, Opponent. A group with no rows is omitted. Days Rest is omitted.

## Position stat sets

Season, career, latest, last five, Stats, and Splits all use the same set for that player. Position comes from ESPN bio, then the roster, then the nflverse row.

| Position | Stats |
|---|---|
| QB | CMP, ATT, CMP%, YDS, TD, INT, RTG. Also rush ATT, YDS, TD when that sample has rushing attempts |
| RB | ATT, YDS, AVG, TD. Also REC, YDS, TD when that sample has targets |
| WR / TE | REC, TGT, YDS, AVG, TD. Also rush ATT, YDS when that sample has carries |
| Defense (DL, LB, DB, and other defensive positions) | TKL, AST, COMB, SACK, TFL, PD, INT |
| K | FGM, FGA, FG%, LNG, XPM, XPA, PTS |
| P | GP and punting yards, average, and long when the cache has those fields |
| KR / PR and other | GP plus return yards and return touchdowns when the cache has those fields |
| OL and positions with no counting stats | Bio and GP. Season and career cards say `Season stats unavailable` when there is no counting line |

Passer rating uses the same formula as NFL team preview. Percentages and averages use one decimal. Counting stats on latest and last five are whole numbers. A missing value displays as `—`.

Last five columns: QB `CMP / YDS / TD / INT`, RB `ATT / YDS / TD / REC`, WR/TE `REC / YDS / TD / TGT`, defense `COMB / SACK / INT / PD`, kicker `FGM / FGA / XPM / PTS`, punter `Punts / YDS / AVG / LNG` when those fields exist, returner `RET / YDS / TD`, otherwise `GP`.

## Data flow

1. The browser opens `/nfl/players/:playerSlug` and requests `GET /api/nfl/players/{player_slug}/profile`.
2. The backend builds a slug from each known name. Exact slug wins. Name variants are used only when they point at one player. An ambiguous slug is a miss.
3. Names come from cached nflverse `player_week`, `player_reg`, and rosters, plus ESPN rosters for all 32 teams. The ESPN roster map supplies ESPN athlete id, team, jersey, position, and headshot.
4. nflverse `player_id` joins to ESPN through the cached roster `espn_id` → `gsis_id` map.
5. Current-season game rows come from `player_week`. Regular season and playoffs both count as played games for latest and last five. Season averages and splits use regular-season rows only. A played game is a row with a positive value in attempts, carries, targets, solo tackles, tackle assists, sacks, field-goal attempts, PAT attempts, punt attempts, punt returns, or kickoff returns. The props board uses the same list without punt attempts.
6. Home / away comes from `game_id` (`away_home` sides already parsed by the props board) or from `team` versus `opponent_team`. Scores and Wins / Losses come from cached `schedules`. If schedules are missing, the Result split is omitted. Team abbreviations are canonicalized with the NFL aliases already in use (`JAC`→`JAX`, `WAS`→`WSH`, `LA`→`LAR`).
7. Stats-tab current and previous season totals come from `player_reg` and `player_post`. Older seasons, career totals, and bio come from ESPN `https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/{id}`.
8. Next game comes from the NFL scoreboard: today first, then up to 10 days ahead. Status is `scheduled`, `live`, or `halftime`. Team matching uses the canonical abbreviations above.
9. The props card loads `GET /api/nfl/props/board` for the selected book and keeps rows whose slug or name matches the profile. Started games are dropped.
10. Conference and division splits use the current 32-team alignment: AFC East, AFC North, AFC South, AFC West, NFC East, NFC North, NFC South, NFC West.

If the weekly cache is missing, the page still loads when ESPN can identify the player. Season, last five, and splits then show their empty states. If ESPN bio or career fails, those cards show unavailable and the rest of the page still renders.

`GET /api/nfl/games/{espn_event_id}` game-leader cards and `GET /api/nfl/games/{espn_event_id}/team-preview` team-leader cards add `name` (full display name) beside `last_name`. Existing fields stay. The UI still shows last name on the card.

OpenAPI export adds `/api/nfl/players/{player_slug}/profile`.

## Payload

`GET /api/nfl/players/{player_slug}/profile` returns:

- `name`, `slug`, `team_abbrev`, `team_name`, `headshot_url`
- `position_group`: `qb`, `rb`, `wr`, `te`, `def`, `k`, `p`, `ret`, or `other`
- `bio`: `position`, `jersey`, `birth_date`, `age`, `height`, `weight`, `experience_years`
- `season`: `label`, `gp`, and the position stat fields, or null
- `career`: `gp` and the position stat fields, or null
- `seasons`: Stats-tab rows with `label`, `team_abbrev`, `gp`, and the position stat fields
- `splits`: `{ title, rows }[]` with `label`, `gp`, and the position stat fields
- `games`: last five, each with `date`, `week`, `home_away`, `opp`, `wl`, `team_score`, `opp_score`, and the position stat fields
- `next_game`: `opp`, `opp_name`, `home_away`, `status`, or null

Stat field names are stable per group, for example QB `cmp`, `att`, `cmp_pct`, `pass_yds`, `pass_td`, `ints`, `rtg`, `rush_att`, `rush_yds`, `rush_td`. Unused extra fields are null.

Invalid or unknown slugs return 404 with `Player not found`. ESPN failure with no cache match returns 502 with `Player is temporarily unavailable`. A found player with a missing cache returns 200 with ESPN identity and empty season, games, and splits.

## Name links

NFL names open `/nfl/players/:playerSlug` the same way NBA names open the NBA profile.

Linked surfaces:

- Game box score player names
- Game leaders and top performers. The card still shows last name. The slug uses the full name.
- Team preview leader cards and Passing / Rushing / Receiving / Defense tables
- NFL props board player names
- Projected starters and the injury report

Links use the same slug helper as the profile route. Hover and keyboard focus match the NBA name links. A name that cannot form a slug stays plain text. WNBA, MLB, and NBA pages stay unchanged.

The NFL game page and NFL props page wrap those surfaces in an NFL player-link provider, matching NBA's `OpenPlayerProvider`.

## Page states

- Loading: same skeleton as NBA
- Unknown player: `Player not found`
- ESPN down and no cache match: `Unable to load player`
- Known player, no games this season: season card says `No games this season`; last five says the same
- ESPN career missing: `Career stats unavailable`
- No counting stats for the position: `Season stats unavailable`
- No upcoming props: the Props card stays hidden
- Failed props request: the rest of the profile still shows. Props shows `No lines` only if the card was already visible
- Missing headshot: first-letter fallback
- Season and last-five numbers can lag until the weekly nflverse job runs. The header next-game line still comes from the live scoreboard.

## Testing

Backend:

- A known slug such as a current starter resolves and returns bio, team, and headshot.
- Position picks the stat set: QB passing, WR receiving, defender tackles/sacks, kicker field goals.
- A dual-threat QB season card includes rushing. A pocket QB with no rush attempts does not.
- Last five is newest first and includes playoff games. Season averages stay regular season.
- Splits cover home/road, wins/losses, month, conference, division, and opponent.
- ESPN id joins to nflverse through the roster map.
- `JAC`, `WAS`, and `LA` canonicalize onto `JAX`, `WSH`, and `LAR` for next-game matching.
- Missing cache still returns ESPN bio when the roster index hits.
- Unknown slug 404. ESPN failure with no cache match 502. Ambiguous slug 404.
- Game-leader and team-leader payloads include full `name`.

Frontend:

- `/nfl/players/:slug` renders header, tabs, and overview cards.
- Stats and Splits tabs switch from the query string, same as NBA.
- Position-specific labels appear for a QB fixture and a WR fixture.
- Empty season, missing career, and not-found states render.
- Box score, leaders, team preview, props, projected starters, and injury-report names link to the profile.
- NBA profile and NBA name links stay unchanged.

## Out of scope

- WNBA and MLB player profiles
- A separate NFL logs endpoint
- Live in-game stat refresh on the profile
- Changing the weekly nflverse job
- Days Rest splits
- Linking names on NBA, WNBA, or MLB pages
