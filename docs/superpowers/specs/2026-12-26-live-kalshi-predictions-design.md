# Live and final Kalshi predictions chart

## Goal

On NBA, WNBA, NFL, and MLB live and final pages, replace the ESPN win-probability board with the same Kalshi **Predictions** box used on preview. The live chart tracks how Kalshi moneylines move during the game, with the x-axis labeled by quarter, or by inning for MLB.

## Decisions

- All four leagues: NBA, WNBA, NFL, and MLB.
- Live, halftime, and final Summary pages use the Predictions box. Halftime counts as in-game, so the chart keeps updating between halves.
- Preview pages stay unchanged: 3-day Kalshi history, date labels, polling until kickoff.
- The ESPN **Win probability** / **Game flow** board leaves live and final Summary. Game-detail payloads may still include ESPN `win_probability`. The live and final UI ignores that field.
- The board title stays **Predictions**. The right side of the header shows **Lines as of** the latest price time. There is no refresh button.
- Prices come from the same Kalshi moneyline series already used on preview: `KXNBAGAME`, `KXWNBAGAME`, `KXNFLGAME`, `KXMLBGAME`. Saved scraper snapshots are not the chart source.
- The live chart plots in-game Kalshi prices only, as a continuous 1-minute line. Preview’s 3-day history does not continue onto the live chart.
- Each team’s percent is that team’s own Kalshi price. The two sides are not renormalized to sum to 100. Displayed values are whole numbers.
- If Kalshi has no usable series, the board stays visible and shows `Predictions unavailable`. ESPN win probability is not a fallback.
- The board shows a **Kalshi** attribution. This site is local research today. A public deployment that shows Kalshi prices needs a Kalshi data license.

## Current gap

Preview already loads `GET /api/{league}/games/{id}/kalshi-prediction` and draws the Predictions box. Those endpoints return an empty timeline with `unavailable_reason: "not_pregame"` once the game is no longer scheduled, and they freeze the series at scheduled kickoff.

Live and final Summary currently show ESPN win probability:

- NBA and WNBA: `WinProbabilityPanel` in `NbaInGameCenter` / `WnbaInGameCenter`
- NFL: `WinProbabilityPanel` in `NflLiveCenter`. `NflFinalCenter` reuses that live center.
- MLB: `MlbWinProbability` in `MlbLiveCenter` and `MlbFinalCenter`

Kalshi 1-minute candles continue after kickoff while the moneyline is open, and remain available after the market closes. The live page can chart that in-game path.

## Layout

The Predictions board occupies the live and final Summary slot that currently holds ESPN win probability.

- Header: **Predictions** on the left, `Lines as of {time}` on the right, and a **Kalshi** label on the board.
- `{time}` is `as_of` in the browser’s local time. If `as_of` is today, format it like `1:21 PM`. If it is not today, include the date, like `Dec 22, 1:21 PM`.
- Chart: away and home lines, period labels on the x-axis, current percents and team marks on the right, with **Now** between the two percents.
- Position every point on the x-axis by `ts`. Do not space points by index.
- NBA, WNBA, and NFL labels: `Q1`, `Q2`, `Q3`, `Q4`, then `OT`, `OT2`, and so on.
- MLB labels: `1`, `2`, `3`, continuing through extra innings.
- While the game is live or at halftime, the axis runs from game start through now. Periods that have not started are omitted. A Q2 game shows `Q1` and `Q2` only.
- After the game is final, the axis covers the full game, including overtime or extra innings if they were played.
- Y-axis tightens around the observed min and max, with padding, matching preview.
- Line colors follow the existing preview Predictions chart for that league.
- Loading: keep the Predictions heading and show `Loading predictions`.
- Missing or failed series with no cached success: keep the heading and show `Predictions unavailable`.

Preview keeps date labels and the 3-day window. Live and final do not use `lastThreeDays`.

## Data flow

1. The live or final page loads game detail as it does today.
2. The Predictions box requests the existing Kalshi prediction endpoint for that league.
3. If the game is still scheduled, the backend keeps today’s pregame series, frozen at scheduled kickoff, and preview behavior is unchanged.
4. If the game is live, at halftime, or final, the backend matches the Kalshi event, fetches in-game candles, and returns period markers. See Matching and In-game window.
5. Live and halftime pages poll every 60 seconds while the Predictions box is mounted and the browser tab is visible. Final pages fetch once and do not poll.
6. The live chart reads this endpoint and does not use ESPN `win_probability`.

When game status changes from scheduled to live, the in-process cache for that game is replaced. A frozen pregame payload is never served as the live series. Frontend query keys include game status so a preview cache entry is not reused on the live page.

`GET` game-detail routes may still include ESPN `win_probability`. Live and final Summary ignore that field.

## Matching

Pregame matching stays as it is for each league: teams, New York date, then kickoff, with the existing abbreviation aliases.

Live and halftime games use the current open-market fetch (`status=open`).

Final games often leave the open book. If no open event matches, search the same series with `status=closed` and `status=settled`, using the same team, date, and kickoff rules. Team market tickers still end with Kalshi’s team abbreviation.

## In-game window

The in-game series starts at game start and ends at the window end.

Game start is the first usable play timestamp:

- NBA, WNBA, NFL: ESPN summary play `wallclock`
- MLB: Stats API `about.startTime` on `feed/live` plays. If that field is missing, ESPN MLB summary play `wallclock`

If no play timestamp exists, game start is scheduled kickoff.

Window end:

- Live or halftime: now
- Final: the last usable Kalshi candle at or after game start

Candles before game start are excluded from the live timeline. The series still uses the existing candle price rules: `price.close_dollars`, then `price.previous_dollars`, then a tight yes bid/ask midpoint. Merge, carry-forward, downsample to at most 1,000 points, and the flat endpoint at window end stay the same as preview. The flat endpoint does not change `as_of`.

Fetch 1-minute candlesticks from game start through window end, in windows of at most 3 days, with a 10-second limit for the whole Kalshi fetch.

## Period markers

Each live or final payload includes `period_markers`: `{ label, start_ts }[]`.

- NBA, WNBA, NFL: one marker at the first play timestamp of each period. Labels are `Q1`–`Q4`, then `OT`, `OT2`.
- MLB: one marker at the first play timestamp of each inning, using the top of the inning when that play has a timestamp. Labels are `1`, `2`, `3`.

A marker is omitted until that period has started. Markers whose `start_ts` falls outside the plotted timeline are omitted.

If play timestamps are missing, the chart still plots Kalshi prices from kickoff to window end, and `period_markers` is `[]`. The axis then has no quarter or inning labels. Quarter lengths are not inferred from the game clock.

Pregame payloads return `period_markers: []`.

## Payload

Each existing Kalshi prediction route keeps its current fields and adds `period_markers`.

NBA example, `GET /api/nba/games/{espn_event_id}/kalshi-prediction`:

- `espn_event_id`
- `source_label`: `Kalshi`
- `kickoff`
- `as_of`: ISO timestamp of the latest usable candle from either team. A carried-forward omitted minute does not count. The flat endpoint does not. Null when the timeline is empty.
- `away_win_pct`, `home_win_pct`: latest percents, 0–100. Null when the timeline is empty.
- `timeline`: `{ ts, away_win_pct, home_win_pct }[]`
- `period_markers`: `{ label, start_ts }[]`
- `unavailable_reason`: `null` on success, otherwise `no_market`, `no_prices`, or `kalshi_error`

WNBA and NFL use the same ESPN event id field. MLB uses `mlb_game_pk`.

Live, halftime, and final games do not return `unavailable_reason: "not_pregame"`. The schema keeps that literal so existing clients still parse.

Invalid ids return 404 with `Game not found`. ESPN or Stats API failure returns 502 with the league’s existing temporary-unavailable message. A found game with no Kalshi match, no usable prices, or a Kalshi failure and no cached success returns 200 with an empty timeline, empty `period_markers`, null percents, null `as_of`, and the matching `unavailable_reason`. HTTP responses use `Cache-Control: no-store`. Log `no_market`, `no_prices`, and `kalshi_error` as separate events.

## Caching

- Pregame success: 60 seconds, frozen at scheduled kickoff, same as today.
- Live and halftime success: 60 seconds.
- Final success: 15 minutes, because the series is finished.
- Failure with no cached success: 15 seconds.
- If a refresh fails and a successful payload is cached, return that payload with its original `as_of`. Retry after 15 seconds.
- Reuse candles older than 15 minutes and fetch only the recent tail.
- Share one in-flight fetch per game.
- If any candle page fails, do not return a partial new series.
- Evict or replace a game’s cache when status changes from scheduled to live, and when a live cache entry is used after the game is final.

## Page states

- Live and final Summary still load if the Kalshi request is slow or empty. Other boards do not wait on Predictions.
- Live and halftime poll Predictions every 60 seconds while the browser tab is visible. There is no manual refresh control.
- A failed poll keeps the last good chart. `Lines as of` continues to show the last successful `as_of`.
- Preview polling still stops at scheduled kickoff.
- Boxscore tabs are unchanged.

## Testing

Backend, for each league:

- A live game returns an in-game timeline after kickoff, plus period markers for started periods.
- A Q2 or inning-2 game does not include markers for later periods.
- A final game matches after markets leave `open`, using `closed` or `settled`.
- Pregame still freezes at scheduled kickoff, returns `period_markers: []`, and keeps date-based preview behavior.
- Candles before game start are excluded from the live timeline.
- Missing play timestamps still return a Kalshi timeline from kickoff, with `period_markers: []`.
- No Kalshi match returns 200 with `unavailable_reason: "no_market"`.
- A Kalshi timeout or a single failed page returns the last successful payload when one exists.
- A Kalshi failure with no cached success returns 200 with `unavailable_reason: "kalshi_error"`.
- Simultaneous requests trigger only one Kalshi fetch.
- Live and final games do not return `not_pregame`.
- Invalid ids return 404. Upstream game-detail failure returns 502.
- Existing pregame tests for matching, candle pricing, merge, and downsample still pass.

Frontend:

- NBA, WNBA, NFL, and MLB live and final Summary show **Predictions** in the old win-probability slot and do not show the ESPN win-probability chart.
- The live chart renders both team lines, current percents, `Lines as of`, the Kalshi label, and quarter or inning labels.
- Unevenly spaced points are positioned by time.
- A live Q2 game labels `Q1` and `Q2` only.
- Empty timeline shows `Predictions unavailable`.
- A failed poll leaves the last good chart on screen.
- Preview pages keep the 3-day date chart and still stop polling at kickoff.
- Live hooks keep polling after kickoff while the game is live or at halftime.

## Out of scope

- Changing preview Predictions layout or the 3-day pregame window
- Refresh button
- Sportsbook consensus or Polymarket series
- Using saved Kalshi snapshots as the chart source
- Removing ESPN `win_probability` from game-detail payloads
- Quarter-end snapshot charts
- Scrubbing or hover readouts on the live Predictions chart
- Kalshi historical candlestick endpoints beyond the current 1-minute batch fetch
- Applying for a Kalshi data license
