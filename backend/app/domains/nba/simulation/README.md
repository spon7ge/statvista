# NBA simulation slot

The page, endpoints, and EV code talk to one engine contract. Swap the engine by adding an adapter and changing `SIMULATION_ENGINE`.

## Contract

`engine.py` defines `SimulationEngine`:

- `name` and `version` go into the cache key
- `is_placeholder` drives the sample-results notice
- `stats` are keys from `prop_stat_keys` (`points`, `threes`, …)
- `supports_score_target` hides the Score control when false
- `simulate(setup, runs, seed)` returns every run, not averages: team score `[runs, 2]` and player stats `[runs, players, stats]`

`service.validate_runs` checks those shapes and that player points add up to the team score.

## Plug in an engine

1. Add `backend/app/domains/nba/simulation/<name>.py` with a class that matches `SimulationEngine`.
2. Teach `load_engine()` in `service.py` to construct it.
3. Add `<name>` to `_KNOWN_SIMULATION_ENGINES` in `backend/app/core/config.py`.
4. Set `SIMULATION_ENGINE=<name>`.

`off` disables runs. `placeholder` returns sample numbers and marks `is_placeholder`.
`nba_v1` calls the service in `services/nba-simulation/` at `SIMULATION_ENGINE_URL`.
The API never imports that package. If the service is down, runs return 503 and
the page says simulations are temporarily unavailable.

## Visitor page

`SIMULATION_CUSTOM_RUNS` and `SIMULATION_GAME_BETS` default to off. Off means
visitors only read finished results: they cannot start a run, edit a lineup, or
pick a score mode, and the page hides spread, total, and moneyline bets plus
cover and over percentages. Player props stay. Turn a setting on to bring that
code back.

With `SIMULATION_ENGINE=nba_v1` or `placeholder`, the API runs each of today's
games once in My model mode after RotoWire posts a usable lineup: the slate date
is today in Eastern time and both teams have five starters. At tip, the last
saved run freezes. That run used the latest RotoWire starters and outs. After
tip the model does not rerun. A finished game shows that pre-tip score against
the actual score, and the opened game also shows the model spread and total
against the closing spread and total. A run that finished after tip is not
graded. If no pre-tip run was saved, the page says the pregame prediction was
not saved. After midnight Eastern the previous slate stays up until RotoWire
posts the new day's projected lineups. A game runs again only when that matched
starter list or RotoWire out list changes, and only while it is still
scheduled. If a listed game starts before its first run finishes, that first
run still goes ahead. Odds, ESPN injury status, a questionable tag, Expected
versus Confirmed with the same players, the nightly stats refresh, a new engine
version, six hours passing, and an API restart do not cause a rerun.

The first run of the day waits until the engine `data_date` has reached the last
date before today with a finished NBA game. If that has not happened by 9:00 AM
Eastern, the run goes ahead and the API logs a warning. `placeholder` has no
`data_date`, so it skips that wait.

Results live in `data/cache/simulations/` as JSON plus `.npz`. They survive a
restart and have no time limit. To force a rerun after an engine change, delete
those files and restart the API.
