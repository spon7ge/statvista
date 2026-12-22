# NFL live game page

## Goal

Add a live NFL game page that follows the NBA live game shell: same broadcast header, Summary and Boxscore tabs, and a two-column Summary. This slice opens from live and halftime matchup cards only.

## Decisions

- Route is `/nfl/games/:espnEventId`.
- Live and halftime NFL matchup cards link to that route. Scheduled and final cards stay unlinkable.
- If a live game goes final while the page is open, the page keeps showing the same Summary and Boxscore.
- A direct visit to a scheduled or final game id still renders if ESPN returns the game. Cards just do not link there yet.
- Header matches NBA: pulsing status label, then away and home score slabs with record, abbreviation, score, logo, and team color.
- Status labels reuse the NFL scoreboard labels, for example `Q3 7:40` or `Halftime`.
- Tabs match NBA live and final: Summary and Boxscore. Summary is the default. `?tab=boxscore` opens Boxscore.
- Data comes from ESPN NFL summary: `https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={id}`.
- The API payload is NFL-specific. Basketball `GameDetail` types stay unchanged.
- The page polls every 18 seconds while status is `live` or `halftime`, matching the NFL scoreboard.
- Back link goes to `/nfl/matchups`.

## Current gap

NFL has `/nfl/matchups` and `/nfl/prop_picks`. There is no NFL game-detail API or page. `gameDetailHref` returns null for NFL, and matchup cards are articles, not links.

## Data flow

1. A live or halftime NFL card opens `/nfl/games/:espnEventId`.
2. The frontend loads `GET /api/nfl/games/{espn_event_id}`.
3. The backend validates the ESPN event id, fetches the NFL summary, and normalizes it.
4. Live and halftime responses cache for 15 seconds. Other statuses cache for 60 seconds. Unknown ids cache as not found for 45 seconds, matching NBA.
5. The page maps the payload and renders the live shell.

Invalid event ids and unknown ESPN events return 404 with `Game not found`. ESPN failure returns 502 with an uncacheable body and `NFL game is temporarily unavailable`.

## Payload

`GET /api/nfl/games/{espn_event_id}` returns:

- `espn_event_id`, `league: "nfl"`, `status`, `status_label`, `game_date`, `venue`, `venue_city`, `venue_state`, `broadcast`, `officials`
- `away` and `home`: `id`, `abbrev`, `name`, `score`, `record`, `color`, `logo_url`
- `line_score`: quarter points for away and home, including OT when present
- `situation`: possession team id, down, distance, yards to end zone, yard line, down-and-distance text, last-play text. Null when ESPN has no usable situation.
- `scoring_plays`: id, team id, text, period, clock, away score, home score
- `drives`: id, team id, description, result, yards, plays, time elapsed, `is_score`, `is_current`
- `win_probability`: current home win percent and a timeline of home win percents
- `box_score`: away and home groups for passing, rushing, and receiving, with ESPN column labels and player rows
- `team_stats`: label plus away and home display values for the comparison rows listed below

Team colors come from ESPN, with the same fallback colors as NBA if ESPN omits them.

## Summary layout

Header and tabs sit above a two-column grid on large screens. The left column is the main column. The right column is the side column.

Left:

1. Field situation graphic
2. Scoring Plays / All Drives feed

Right:

1. Score by quarter
2. Win probability
3. Top Performers
4. Team Stats
5. Game Info

On small screens the columns stack in that same order: field, feed, then the side cards.

## Field

The field is a situation graphic. There is no play animation.

- Green field, yard lines, hash marks, and team-colored end zones with abbreviations.
- Offense always drives left to right toward the defense's end zone.
- Ball sits on the line of scrimmage.
- Blue line is the line of scrimmage. Yellow line is the first-down marker.
- Above the field: possession, down, distance, and ball spot, for example `KC ball · 2nd & 7 at NE 13`.
- Below the field: last-play text.
- Ball spot, down, and distance come from the latest play.
- On kickoff, punt, or missing situation, show the field and last-play text, and hide the ball, line of scrimmage, and first-down markers.
- At halftime, keep the last live situation on the field.

## Scoring Plays and All Drives

One feed under the field, with the same pill toggle pattern as NBA.

- Default is Scoring Plays.
- Scoring play cards use team color, play text, quarter and clock, and the score after the play. Newest first while the game is live or at halftime.
- All Drives shows one card per drive, newest first, including the current drive.
- Each drive card shows team, result, and ESPN description. Result is ESPN `displayResult`, or `In progress` for the current drive.
- Drive cards do not expand into play-by-play in this slice.
- Empty scoring plays: `No scoring plays`. Empty drives: `No drives available`.

## Side cards

**Score by quarter.** Away and home rows, columns 1–4, OT when the game has overtime periods, and total.

**Win probability.** Same chart treatment as NBA, using team colors. Hide the card when ESPN has no timeline.

**Top Performers.** Four cards in this order: Pass Yds, Rush Yds, Rec Yds, Scrim TD. Each card is the game leader for that stat from either team. Scrim TD is rushing touchdowns plus receiving touchdowns. Ties go to the home player. Hide the section when the box score has no skill-position stats yet.

**Team Stats.** Same comparison card as NBA. Rows, in order:

- 1st Downs
- Total Yards
- Passing
- Rushing
- Comp/Att
- 3rd down
- Red Zone
- Turnovers
- Penalties
- Possession

Each row shows ESPN display values. Numeric rows highlight the leader: higher is better for 1st Downs, Total Yards, Passing, and Rushing; fewer Turnovers is better. Comp/Att, 3rd down, Red Zone, Penalties, and Possession show display text and do not highlight a leader. Hide the card when team stats are missing.

**Game Info.** Same as NBA: date, broadcast, venue, city and state, officials. The referee is labeled Head Official.

## Boxscore

The Boxscore tab uses the NBA team toggle: one team at a time, away selected first when that team has rows.

For the selected team, show three tables:

- Passing: C/ATT, YDS, AVG, TD, INT, SACKS, RTG
- Rushing: CAR, YDS, AVG, TD, LONG
- Receiving: REC, YDS, AVG, TD, LONG, TGTS

Kicking, defense, fumbles, and returns stay out of this slice. If a group has no athletes, omit that table. If the box score is missing, show `Boxscore unavailable`.

## Page states

- Loading: same skeleton pattern as the NBA game page.
- Unable to load, including 404 and 502: `Unable to load game` and the back link.
- Missing optional sections hide or show the empty copy above. The header and field still render when the game itself loaded.

## Testing

Backend:

- ESPN NFL summary maps situation, scoring plays, drives, line score, win probability, box score groups, team stats, and game info.
- Live last-play fields become the situation used by the field.
- Missing situation yields `situation: null`.
- Invalid ids return 404. ESPN failure returns 502 with an uncacheable body.

Frontend:

- `gameDetailHref` returns `/nfl/games/:id` for live and halftime NFL games, and null for scheduled and final NFL games.
- Live and halftime NFL matchup cards are links. Scheduled and final NFL cards are not.
- `/nfl/games/:espnEventId` renders the NBA-style header, Summary and Boxscore tabs, field, Scoring Plays default feed, and the side cards.
- All Drives shows drive cards with result and description.
- Field hides markers when situation is missing, and orients the offense left to right.
- Top Performers shows Pass Yds, Rush Yds, Rec Yds, and Scrim TD.
- Boxscore team toggle switches Passing, Rushing, and Receiving tables.
- The page polls while the game is live or at halftime.

## Out of scope

- Linking scheduled or final NFL cards
- Pregame preview
- Play animation
- Expandable drive play-by-play
- Kicking, defense, fumble, and return box score tables
- Player drawers
- Odds on the NFL game page
