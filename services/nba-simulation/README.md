# NBA game simulation

Everything needed to simulate a day's NBA games and hand the results to a website.
The betting code, notebooks and tests are left out.

## How it fits your site

The simulation is Python and takes minutes per game, so don't run it when a visitor clicks.
Run it on a schedule, then have the site read the saved JSON:

1. `update_data.py` refreshes stats and lineups.
2. `run_slate.py` simulates the games and writes `output/<date>/`.
3. The site loads those files. A "Simulate" button picks one of the saved simulated games.

`output/2026-12-10/` is a finished example with 3 games, so you can build the page before setting anything else up.

## Run it

Needs Python 3.12 or newer.

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run_slate.py --date 2026-12-10 --game CHI@ORL   # try the sample
.venv/bin/python update_data.py                                  # real data
.venv/bin/python run_slate.py                                    # today's games
```

On Windows use `.venv\Scripts\python`. On a Mac, xgboost may also need `brew install libomp`.

`--sims 2000` is quicker than the default 10,000. `--workers` sets how many games run at once.

## Spreads

With a spread and total, the average result lands close to them. Without them the games still
run, but favorites look too weak. Add them to `lines.json`. The spread is the home team's, so
-7.5 means the home team is favored:

```
{"2026-12-10": {"CHI@ORL": {"spread": -7.5, "total": 220.5}}}
```

Or copy your Pinnacle snapshots into `data/props/pinnacle/nba/` and they are picked up.

## The JSON

`output/<date>/index.json` lists the games (`games`), and any that could not run with the reason (`skipped`).
Each game file, such as `CHI-ORL.json`, has:

- `projection`: win chances (0 to 1), average score, margin and total
- `teams.home` and `teams.away`: team totals, and each player's averages plus `range`,
  which is [10th percentile, median, 90th percentile]
- `samples`: 50 single simulated games. Player rows follow the order of
  `teams.<side>.players`, and the columns are listed in `sample_columns`
- `notes`: anything unusual, such as an injured player who could not be matched

```js
const game = await (await fetch("/output/2026-12-10/CHI-ORL.json")).json();
const played = game.samples[Math.floor(Math.random() * game.samples.length)];
console.log(`${game.away} ${played.away_pts}, ${game.home} ${played.home_pts}`);
```

## What is in here

| Path | What it is |
|---|---|
| `run_slate.py`, `update_data.py` | New scripts. The first replaces the notebook |
| `game_simulation_engine/`, `src/` | Your code, unchanged, only the files the scripts use |
| `models/saved_models/` | The two trained minutes models |
| `data/` | 2026-27 box scores and play-by-play through Dec 13, 2026 |

The Dec 10 sample lineups are the real starting fives. The out list was filled in
afterwards from who did not play, because the saved lineup files don't include injuries.

## Limits

- stats.nba.com often blocks cloud servers. If `update_data.py --stats` times out on your host,
  run both scripts on your own computer and upload `output/`.
- RotoWire shows only today's games for free, so run the slate on game day.
- Only the 2026-27 season is included. The minutes model also reads earlier seasons when present.
  To add them, copy your `data/silver/nba/<season>/` folders in.
- `data/bronze/player_positions/nba_2027_players.csv` was rebuilt from the box scores, so
  replace it with your own copy if you have one.
