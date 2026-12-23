# NFL preview Kalshi predictions chart
## Goal

On the NFL preview page, replace the ESPN matchup prediction bar with a Kalshi Predictions chart. The chart shows each team’s win chance from market open through kickoff, in the same layout as Kalshi’s Predictions panel.

## Decisions

- NFL preview only. NBA, WNBA, and MLB preview pages stay unchanged.
- The ESPN split bar is removed from the NFL Preview tab.
- The board title is **Predictions**. The right side of the header shows **Lines as of** the latest price time. There is no refresh button. The Preview tab polls this endpoint every 60 seconds while the browser tab is visible, and stops at scheduled kickoff.
- Prices come from Kalshi NFL moneyline markets (`KXNFLGAME`), fetched live by our API. Saved scraper snapshots are not the chart source.
- The chart uses 1-minute candlesticks from the batch endpoint, then downsamples on the server by time bucket to at most 1,000 points.
- Each team’s percent is that team’s own Kalshi price. The two sides are not renormalized to sum to 100. Displayed whole numbers can therefore read 74% / 27%.
- If Kalshi has no usable series, the board stays visible and shows `Predictions unavailable`.
- Live and final NFL pages keep the existing in-game ESPN win probability chart. The prediction endpoint returns an empty timeline with `not_pregame` for those games.
- The board shows a **Kalshi** attribution. This site is local research today. A public deployment that shows Kalshi prices needs a Kalshi data license.

## Current gap

The NFL Preview tab shows `NflMatchupPrediction`: one ESPN `predictor.gameProjection` pair. For Texans–Eagles that is a single 74% / 26% bar. ESPN does not provide a pregame prediction timeline. Kalshi does: `KXNFLGAME-26DEC24HOUPHI` opened on 2026-12-15, and 1-minute candlesticks are available from the public markets API.

Live 1-minute responses omit quiet minutes. On 2026-12-23, Texans–Eagles had 3,827 Houston candles and 4,225 Philadelphia candles across about 11,710 minutes. Jacksonville–Dallas also skipped minutes and often had a null trade close. The chart cannot require both teams to print a candle in the same minute, and it cannot space points by index.

## Layout

The Predictions board stays on the Preview tab under Odds and above the injury report.

- Header: **Predictions** on the left, `Lines as of {time}` on the right, and a **Kalshi** label on the board.
- `{time}` is `as_of` in the browser’s local time. If `as_of` is today, format it like `1:21 PM`. If it is not today, include the date, like `Dec 22, 1:21 PM`.
- Chart: away and home lines, date labels on the x-axis, current percents and team marks on the right, with **Now** between the two percents.
- Position every point on the x-axis by `ts`. Do not space points by index.
- Extend both lines at their last usable price to the earlier of now and scheduled kickoff. This added endpoint does not change `as_of`.
- Line colors: start from each team’s primary color, lightening any stroke below 0.15 relative luminance. If the two strokes have a CIEDE2000 difference below 10, try the home team’s alternate color, then the away team’s, applying the same lightening. If no pair reaches 10, draw the home line dashed. NFL game detail must include `alternate_color` from ESPN for this fallback. A check of the 496 primary pairs after lightening found that a threshold of 20 flags 184 pairs, including Texans–Eagles and Lions–Patriots. A threshold of 10 still catches near-duplicates such as Panthers–Lions, 49ers–Chiefs, and Patriots–Seahawks. Texans `#021018` and Eagles `#06424d` lighten to strokes about 10.5 apart, so those two dark hues stay solid. Texans alternate `#eb0028` is the fallback if a pair still fails.
- Y-axis tightens around the observed min and max, with padding. Draw a 50% line when 50 falls inside that range.
- Display percents as whole numbers.
- Loading: keep the Predictions heading and show `Loading predictions`.
- Missing or failed series with no cached success: keep the heading and show `Predictions unavailable`.

## Data flow

1. The Preview tab loads `GET /api/nfl/games/{espn_event_id}` as it does today.
2. If the game is still scheduled, the Preview tab requests `GET /api/nfl/games/{espn_event_id}/kalshi-prediction`, then polls every 60 seconds while Preview is open and the browser tab is visible. Polling stops at ESPN’s scheduled kickoff.
3. The backend loads the ESPN NFL game. If status is not scheduled, return an empty timeline with `unavailable_reason: "not_pregame"`. Otherwise match it to a Kalshi `KXNFLGAME` event. See Matching.
4. The backend resolves both team markets. Live Kalshi tickers use `LAR`, `JAC`, and `WAS`. ESPN uses `LAR`, `JAX`, and `WSH`. Canonical aliases are `JAC`→`JAX`, `WAS`→`WSH`, and `LA`→`LAR`. Kalshi does not use `LA` on these NFL moneylines.
5. Fetch 1-minute candlesticks for both markets using `GET /markets/candlesticks`, from market open through the earlier of now and scheduled kickoff, in windows of at most 3 days. Two markets over 3 days is 8,640 requested periods, under the batch cap of 10,000. Fetch the windows in parallel, with a 10-second limit for the whole Kalshi fetch. Deduplicate by market and `end_period_ts`, because `start_ts` and `end_ts` are inclusive.
6. For each candle, use `price.close_dollars`, then `price.previous_dollars`, then the yes bid/ask midpoint. Use the midpoint only when both quotes exist, both are strictly between 0 and 1, and the spread is at most $0.10. Otherwise the candle has no usable price. Because `previous_dollars` comes first, the midpoint mostly applies before a market’s first trade. A quiet market does not move just because the quotes moved.
7. Merge both series on the union of timestamps, carrying each side’s last usable price forward. Start at the first timestamp where both sides have a price. Downsample by time bucket to at most 1,000 points, keeping the first, last, minimum, and maximum of each side. Then append the flat endpoint at the earlier of now and scheduled kickoff if that time is after the last real point.
8. Cache completed candle history in process. On later requests, reuse candles older than 15 minutes and fetch only the recent tail. Share one in-flight fetch per game so simultaneous visitors do not each start a full download. Cache a successful payload for 60 seconds. Evict a game’s candle history and payload after scheduled kickoff. The HTTP response uses `Cache-Control: no-store`.
9. The Preview chart reads this endpoint and does not use ESPN `matchup_prediction`.

`GET /api/nfl/games/{espn_event_id}` may still include ESPN `matchup_prediction`. The NFL preview UI ignores that field. Add `alternate_color` to each NFL game-detail team from ESPN `alternateColor`.

If a refresh fails or times out, return the last successful payload for that game with its original `as_of`. Return an empty timeline with `kalshi_error` only when no successful payload is cached. Retry after 15 seconds. If any candle page fails, do not return a partial new series.

The series freezes at ESPN’s scheduled kickoff even if the game starts late. That is intentional.

## Payload

`GET /api/nfl/games/{espn_event_id}/kalshi-prediction` returns:

- `espn_event_id`
- `source_label`: `Kalshi`
- `as_of`: ISO timestamp of the latest usable candle from either team. A candle priced from `close_dollars`, `previous_dollars`, or a valid midpoint counts. A carried-forward omitted minute does not. The flat endpoint at now or kickoff does not. Null when the timeline is empty.
- `away_win_pct`, `home_win_pct`: latest percents, 0–100, as numbers that may include decimals. Null when the timeline is empty.
- `timeline`: `{ ts, away_win_pct, home_win_pct }[]`
- `unavailable_reason`: `null` on success, otherwise `no_market`, `no_prices`, `kalshi_error`, or `not_pregame`

Invalid ESPN event ids return 404 with `Game not found`. ESPN failure returns 502 with `NFL game is temporarily unavailable`. A found scheduled game with no Kalshi match, no usable prices, or a Kalshi failure and no cached success returns 200 with an empty timeline, null percents, null `as_of`, and the matching `unavailable_reason`. A live or final game returns 200 with `unavailable_reason: "not_pregame"`. Log `no_market`, `no_prices`, `kalshi_error`, and `not_pregame` as separate events. The UI shows `Predictions unavailable` for the empty scheduled-game cases.

## Matching

- Use one alias list everywhere: `JAC`→`JAX`, `WAS`→`WSH`, `LA`→`LAR`. Live Kalshi NFL moneyline tickers observed on 2026-12-23 use `LAR`, `JAC`, and `WAS`.
- Convert ESPN kickoff to the `America/New_York` calendar date. ESPN’s UTC date prefix is not enough: Texans–Eagles is `2026-12-25T01:15Z`, which is still Dec 24 in New York.
- Find Kalshi events with the same away and home teams. Prefer an exact New York date match. If none exists, take the unique event whose encoded date is within 3 days of the ESPN New York date. This covers a postponed game whose Kalshi event id keeps the original date.
- If more than one Kalshi event remains, pick the event whose scheduled time is closest to ESPN kickoff.
- Team market tickers end with Kalshi’s team abbreviation.

## Page states

- Preview still loads if the Kalshi request is slow or empty. Other boards do not wait on Predictions.
- Team tabs are unchanged.
- The chart is Preview-only. It does not appear on live or final Summary.
- Preview polls Predictions every 60 seconds while the browser tab is visible, and stops at scheduled kickoff. There is no manual refresh control.
- A failed poll keeps the last good chart. `Lines as of` continues to show the last successful `as_of`.

## Testing

Kalshi Texans–Eagles fixtures captured on 2026-12-23, before kickoff:

- `backend/tests/fixtures/kalshi_nfl_houphi_markets.json`
- `backend/tests/fixtures/kalshi_nfl_houphi_candlesticks.json.gz`

Backend:

- ESPN Texans–Eagles maps to `KXNFLGAME-26DEC24HOUPHI` and both team markets.
- `JAC`, `WAS`, and `LAR` Kalshi ids map onto ESPN `JAX`, `WSH`, and `LAR`. Cover all 32 team abbreviations.
- A rescheduled game still matches when Kalshi keeps the original date in the event id, if that date is within 3 days.
- Batch 1-minute candles page across a range longer than 3 days, and a repeated candle at a page boundary is kept once.
- Last-trade close is preferred; missing trades carry the previous price, then a tight bid/ask midpoint.
- An empty or wide book does not invent a midpoint price.
- A minute present for only one team still produces a merged point by carrying the other side forward.
- The series ends at scheduled kickoff, even if later in-game candles exist.
- Downsampling uses time buckets, keeps at most 1,000 points, and includes first, last, min, and max.
- `as_of` does not advance on carried-forward omitted minutes or on the flat endpoint.
- No Kalshi match returns 200 with `unavailable_reason: "no_market"`.
- A Kalshi timeout or a single failed page returns the last successful payload when one exists.
- A Kalshi failure with no cached success returns 200 with `unavailable_reason: "kalshi_error"`.
- Simultaneous requests trigger only one Kalshi fetch.
- Live and final games return `unavailable_reason: "not_pregame"`.
- Invalid ids return 404. ESPN failure returns 502.

Frontend:

- NFL Preview shows **Predictions** under Odds and does not show the ESPN split bar.
- The chart renders both team lines, current percents, `Lines as of`, and the Kalshi label.
- Unevenly spaced points are positioned by time.
- The line extends flat to now, or to kickoff if that is earlier.
- `Lines as of` includes the date when `as_of` is not today.
- Empty timeline shows `Predictions unavailable`.
- A failed poll leaves the last good chart on screen.
- Two dark colors with clearly different hues both stay solid.
- NBA, WNBA, and MLB preview pages still show the ESPN matchup prediction bar.

## Out of scope

- NBA, WNBA, and MLB preview charts
- Refresh button
- Sportsbook consensus or Polymarket series
- Using saved Kalshi snapshots as the chart source
- Changing the live in-game win probability chart
- Removing ESPN `matchup_prediction` from the NFL game-detail payload
- Kalshi historical candlestick endpoints
- Applying for a Kalshi data license
