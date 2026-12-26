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
