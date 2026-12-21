# NFL Games: live now and rest of the slate

## Goal

Add an NFL Games page that shows scores the same way NBA, WNBA, and MLB Games do: **Live now** and **Rest of the slate**. Date navigation lands only on dates that have NFL games. If today has no games, the page opens on the next date that does.

## Decisions

- Route is `/nfl/matchups`.
- NFL joins the Games league pills after NBA. Tennis stays Props-only.
- From `/nfl/prop_picks`, the sidebar Games link goes to `/nfl/matchups`.
- One game date is shown at a time. Previous and next skip dates with no games.
- The date label shows the selected game date, for example `Thu, Dec 24`. When the selected date is today, the label is `Today`.
- Default date when `?date=` is missing or invalid:
  1. Today, if today has games.
  2. Otherwise the next later date that has games. Tuesday opens Thursday when that week has a Thursday game, otherwise Sunday.
  3. After the last game date of the season, the last game date.
- `?date=` may select any date that has games, including past dates.
- A `?date=` value that is a real calendar day with no NFL games is replaced with the default date above.
- This slice shows scores and status only. Cards are not links. Odds and an NFL game page are out of scope.
- Game dates come from ESPN events, not a hardcoded Thursday/Sunday/Monday list. Wednesday, Friday, and Saturday appear when those dates have games. Tuesday stays hidden because the 2026 season has no Tuesday games.
- Preseason, regular season, and playoffs are included.

## Current gap

NFL already has `/nfl/prop_picks`. `sectionHref("nfl", "Games")` returns null, Games pills omit NFL, and there is no NFL scoreboard API. `gameDetailHref` would send a non-NBA ESPN id to `/games/:id`, which is the WNBA game page, so NFL cards must not produce a detail href.

## Data flow

1. Backend reads ESPN NFL scoreboard: `https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard`.
2. `GET /api/nfl/scoreboard?date=YYYY-MM-DD` returns that ET date's games.
3. `GET /api/nfl/scoreboard/today` returns the current slate date, using the same 3:00 AM ET rollover as NBA.
4. `GET /api/nfl/scoreboard/dates` returns the sorted unique ET dates that have at least one NFL game in the current ESPN season window, from preseason through the Super Bowl. The list is cached.
5. The frontend loads the date list, picks the selected date, then loads that date's scoreboard.
6. While any game on the selected date is not final, and the selected date is today, the scoreboard polls on the NBA cadence.

Scoreboard JSON matches the NBA scoreboard shape, with `league: "nfl"`:

- `date`, `fetched_at`, `games[]`
- each game: `id`, `espn_event_id`, `status`, `status_label`, `start_time_et`, `venue`, `venue_city`, `away`, `home`
- each team: `abbrev`, `name`, `score`, `record`, `logo_url`

Scheduled games have `score: null`.

## Date list

The date list is the source of truth for arrows and for the default date. It is built from ESPN event start times converted to America/New_York. A date is included when ESPN returns one or more events for that ET day.

The frontend does not infer game days from the weekday.

If the date-list request fails, the page falls back to today and uses the same loading, error, and empty states as the other Games pages.

## Status labels

Reuse the NBA status values: `scheduled`, `live`, `halftime`, `final`.

- Postponed, canceled, suspended, and delayed stay `scheduled` with those labels, and never become `Final`.
- Scheduled games show kickoff in ET, for example `1:00 PM ET`.
- Live games show quarter and clock when ESPN provides both, for example `Q2 8:21`. Otherwise use ESPN short detail, or `Live`.
- Halftime is `Halftime`.
- Completed games are `Final`. If ESPN short detail already marks overtime, use that detail, for example `Final/OT`.
- Scores stay hidden until status is not `scheduled`.

## Overnight games

Sunday and Monday night games that are still `live` or `halftime` after midnight ET stay on `/api/nfl/scoreboard/today` until the 3:00 AM ET slate rollover, matching NBA overnight carryover.

## UI

`/nfl/matchups` uses the existing Games chrome: title, league pills, date nav, and the matchup card grid.

- **Live now** lists `live` and `halftime` games.
- **Rest of the slate** lists scheduled and final games.
- Cards show logos, names, records, scores when the game has started, status, and venue.
- Cards render as articles, not links.
- Empty selected date: `No games on this slate`.
- Scoreboard load failure with no previous data: `Unable to load games`.

Games pill order: MLB, WNBA, NBA, NFL.

## Out of scope

- NFL game detail pages
- Odds on NFL matchup cards
- Tennis Games
- Changes to the NFL props board

## Testing

Backend:

- ESPN NFL payload maps to scoreboard fields, hidden scheduled scores, and the status labels above.
- Date list skips empty days and includes a Wednesday, Friday, or Saturday when the fixture has games on those dates.
- Today endpoint uses the 3:00 AM ET rollover and overnight live carryover.
- Scoreboard routes return 502 with an uncacheable body when ESPN fails.

Frontend:

- Default date is today when today has games, otherwise the next game date.
- Previous and next move only across the date list.
- A `?date=` with no games is replaced by the default date.
- `/nfl/matchups` renders Live now and Rest of the slate from a mocked NFL scoreboard.
- Games pills include NFL and link to `/nfl/matchups`.
- NFL cards have no game-detail link.
- Sidebar Games from `/nfl/prop_picks` goes to `/nfl/matchups`.
