# NFL Games: live, upcoming, then finished

## Goal

On `/nfl/matchups`, replace the **Live now** and **Rest of the slate** sections with one card grid. Live games come first, then upcoming games, then finished games.

NBA already uses this layout. WNBA and MLB keep the current two-section layout until a later change.

## Page behavior

- No group headings on the NFL Games page.
- Cards stay in the existing two-column grid.
- Order:
  1. Live and halftime
  2. Upcoming: `scheduled`, including postponed, canceled, delayed, and suspended
  3. Finished: `final`
- Within each group, keep the current scoreboard order.
- Empty groups do not render. A fully finished slate is just the finished cards.
- Loading, empty, and error copy stay the same: skeletons, `No games on this slate`, and `Unable to load games`.
- League pills, card links, and NFL date navigation stay unchanged. NFL still only offers dates that have games.

## Architecture

`MatchupsPanel` already has an optional `layout` prop. The default remains Live now / Rest of the slate. NBA already passes `layout="status-order"`.

NFL passes the same layout. The panel sorts from each card's existing `status`. No API or scoreboard payload changes.

Halftime stays with live, matching `isInProgressStatus`.

## Testing

- NFL page tests assert the new order and that the old headings are gone.
- The existing NBA page test still asserts status-order.
- WNBA and MLB page tests still expect the old headings.
- Existing panel tests keep Live now / Rest of the slate as the default, and still cover status-order.

## Out of scope

- Changing WNBA or MLB Games layout
- New section headings
- Re-sorting within a group by start time or clock
- Changing NFL date navigation
- Odds, game-detail, or scoreboard API changes
