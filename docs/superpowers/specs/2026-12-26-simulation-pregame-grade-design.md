# Simulation pregame grade

Date: 2026-12-26

## Goal

On the simulations page, people can see the model's last pre-tip prediction for a finished game and how that prediction compared with the actual score and the closing spread and total.

## What counts as the prediction

The graded run is the last saved My model run that finished before tip.

That run uses the latest RotoWire starters and the RotoWire outs from the main roster at the time of the run.

At tip, that saved run freezes. After tip the model does not rerun, even if RotoWire later changes a starter or an out.

A run that finishes after tip does not count. If no run finished before tip, the page says the pregame prediction was not saved.

Tonight's already-saved December 26 runs finished after those games were final. They are not graded.

## Where it shows

Finished slate cards show the model score and the actual score.

Opening a finished game shows:

- model score versus actual score
- model spread versus closing spread, using the run's average home margin
- model total versus closing total, using the run's average total

Upcoming and live games keep the current prediction view. Live games do not show a final grade.

## Closing lines

The close is the last main spread and total before tip.

Book order is the same as the current market line: DraftKings, then FanDuel, then Pinnacle, then any other book already on the board.

If a close is missing, that line stays blank. The page does not invent a spread or total.

The current live or postgame market line is not used as the close.

## Data

The frozen run stays in `data/cache/simulations/`.

Actual scores come from the NBA game detail or scoreboard.

Closing spread and total come from the existing NBA game closing quotes.

The listed-game payload needs the actual score and the closing spread and total when the game is final, so the slate cards can render without opening every game.

## Out of scope

- Player box-score grading
- Winner-only hit/miss as the only grade
- A separate results page
- Grading a post-tip catch-up run
- Changing the engine, minutes, or calibration

## Testing

- A run that finishes before tip is kept after the game goes live and final.
- A lineup change after tip does not start a new run.
- A run that finishes after tip is not used as the pregame prediction.
- A finished card shows model score and actual score.
- The opened final game shows model spread and total against the close.
- A missing close leaves that line blank.
