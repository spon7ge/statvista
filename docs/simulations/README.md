# How simulations work

The Simulations page plays one NBA game 10,000 times on a computer, possession by possession, and reports what happened across all of those games. The projected score is an average, a win chance is a share of games won, and a bet's edge is how often it won compared with what its price needs.

Only NBA games that haven't started can be simulated.

## The short version

1. **Set up the game.** The site gathers rosters, projected starters, injuries and betting lines.
2. **Project minutes.** A trained model estimates each player's minutes, adjusted so each team totals 240.
3. **Project pace.** Recent team pace, adjusted for who is playing, gives the expected number of possessions.
4. **Match the score, if asked.** Shooting is nudged until the average game lands on the sportsbook line or the score you set.
5. **Play the games.** Each one draws its own minutes, pace and shooting, then runs one possession at a time.
6. **Summarize.** The 10,000 results become the projected score, box score, charts and best bets.

## What runs where

```mermaid
flowchart LR
    Page[Simulations page] --> API[Site API]
    Sources[Rosters, starters, injuries, odds] --> API
    API -->|setup| Engine[Simulation service, port 8200]
    Engine -->|every game's result| API
    Data[Box scores and play-by-play] --> Engine
```

The API and the engine are separate programs that talk over HTTP. The API gathers the inputs, saves results and prices bets. The engine only plays games. If the engine is down, the page says simulations are temporarily unavailable; it never fills in sample numbers.

## The three score modes

| Mode | What sets the average score | Bets shown |
|---|---|---|
| **Vegas line** (default) | The sportsbook spread and total | Player props only |
| **My model** | Pace, minutes and player stats, with no betting line | Player props, spread, total and moneyline |
| **Custom** | The margin and total you pick | Player props only |

Spread, total and moneyline bets are hidden in Vegas and Custom modes because the average score was an input. Comparing it with the line it was set to would prove nothing.

For the same reason, lineup changes in Vegas mode move player stats but not the average score. Use My model to see a lineup change move the score.

Vegas mode uses the first book with both a spread and a total, trying DraftKings, FanDuel, Pinnacle, then the rest. If no line is out, the page starts on My model.

## Before the games: the inputs

### Minutes

An XGBoost model predicts minutes from recent and season averages, starting status, rest, home court, depth at the position and who is out. Then:

- An injured player's minutes go to teammates at the same position first.
- Most players can't be projected far above their recent high.
- The rotation is 8 to 11 players, based on how many the team has been using.
- The total is scaled to 240.

### Pace

Each team's recent pace is blended with the league average, then adjusted for tonight's players. The two are combined into one expected pace per 48 minutes.

### Player rates

| Rate | What it answers |
|---|---|
| Usage | Who takes this play? |
| Play mix | Is it a turnover, a trip to the line or a shot, and from where? |
| Shooting | Does it go in? |
| Assists | Was the basket assisted, and by whom? |
| Rebounds | Who gets the miss? |

Recent games count more: a game loses half its weight after 10 more games for usage and assists, and after 20 for shooting and rebounds. Every rate is also pulled toward the league average, strongly for players with few minutes or attempts. That stops one hot night from looking like real skill.

The opponent's defense adjusts shooting at the rim and in the paint only. Other zones were tested and didn't improve predictions.

## Matching a score

Vegas and Custom modes need the average game to land on a target. The engine plays batches of 750 practice games, compares the average with the target, and raises or lowers each team's shooting. Once it gets close, it averages several batches so it isn't chasing luck.

This sets the average only. Single games still vary widely: in the test runs below, the margin's standard deviation was about 15 to 16 points.

## One simulated game

**Before tip-off**, the engine draws:

- **Minutes:** each projection plus a real error from the model's past predictions, scaled back to 240.
- **Shooting:** a make rate for each player, plus one good or bad shooting night shared by the whole team.
- **Possessions:** a number around the expected pace.

**Each possession** follows this loop:

```mermaid
flowchart TD
    A[Pick who uses the play] --> B{What happens?}
    B -->|Turnover| E[Other team's ball]
    B -->|Shot made| C[Maybe an assist or and-one] --> E
    B -->|Free throws, last one made| E
    B -->|Shot or last free throw missed| D{Who rebounds?}
    D -->|Defense| E
    D -->|Offense| A
```

**On top of that loop:**

- **Home court** is worth about 1.4 points.
- **Margin pull:** shooting is nudged slightly toward the expected margin during the game. Without it, simulated margins come out too wide.
- **Blowouts:** if a lead reaches 20 in the last six minutes of regulation, starters lose about 3 minutes to the bench.
- **Last two minutes:** a game clock takes over. Trailing teams foul and shoot more threes, and leading teams run clock, at rates taken from real games.
- **Overtime:** ties play five-minute periods, mostly with each team's five heaviest-minute players.

Every player's points add up to the team's score in every game. The API checks this and rejects a result that fails.

## After the games: the results

| On the page | How it's calculated |
|---|---|
| Projected score | Average points per team |
| Win chance | Share of games won |
| Score and points ranges | 10th to 90th percentile, so about 8 in 10 games land inside |
| Margin and total charts | Count of games at each result |
| Box score | Average minutes, points, rebounds, assists and threes |
| One game | The box score of a single simulated game |

### Best bets

For each price at your chosen book, the API counts how often the bet won, lost or pushed:

```
EV per $1 = win share × profit per $1 − loss share
```

**Example:** a −110 bet pays about $0.91 per $1. If it wins 56% of simulated games and loses 44%, EV is 0.56 × 0.91 − 0.44 = about +$0.07, or 7%.

- Only bets above 0.5% EV are listed.
- Props cover points, rebounds, assists, threes and their combinations.
- A player's props count only the games they played in, and are skipped if they played in under half.
- PrizePicks picks without a listed price are treated as −137.
- Stale books and Underdog are left out.
- The ± beside EV covers luck from running a limited number of games. It does **not** cover the model being wrong.

## Changing the lineup

You can set minutes, swap starters or rule a player out. A player you set keeps that number, and teammates share the rest of the 240. There is one exception, listed under [Known limits](#known-limits).

## Speed and saved results

- **Same setup, same answer.** The random seed comes from the setup, so repeating a run gives the same result.
- **Runs are saved** for 6 hours, up to the 20 most recent. A changed lineup, line, engine or data date starts a new run.
- **Today's games are prepared ahead.** Every 15 minutes the API runs the default setup for today's upcoming games that have a line.
- **Limits:** two simulations at a time, and 8 custom requests per minute per visitor.

A 10,000-game request plays more than 10,000 games because of the practice games it plays first. Measured on a 4-core cloud machine with three runs going at once, using box scores only:

| Mode | Games played | Time |
|---|---|---|
| Vegas line | 15,250 | 37 seconds |
| My model | 30,000 | 71 seconds |

My model takes longer because it plays two extra full sets first: one to find the matchup's average margin and one to find how often it becomes a blowout.

## Keeping the data fresh

The engine reads `services/nba-simulation/data/`, which is not in git. `refresh_data.py` updates it once. `nightly.py` updates it every day at 3:00 AM Pacific for as long as you leave it running; Docker Compose doesn't start it for you. A failed refresh keeps the last good copy. The engine picks up new data without a restart. If the data is more than 3 days behind the last finished game, the page flags its date.

stats.nba.com often blocks cloud servers, so you may need to refresh on your own computer and copy the folder over. See [docker/README.md](../../docker/README.md).

## Turning it on

Set `SIMULATION_ENGINE` for the API:

| Value | Result |
|---|---|
| `off` (default) | The page says "Coming soon" |
| `placeholder` | Made-up sample numbers for working on the page |
| `nba_v1` | The real engine, found at `SIMULATION_ENGINE_URL` |

The main [README](../../README.md) has the commands to run it locally.

## Known limits

- **Set minutes aren't held in blowouts.** When a game turns into a blowout, the engine goes back to the minutes it drew before your change was locked in. In a test with one starter set to 20 minutes, that player got exactly 20 in every non-overtime close game but almost never in blowouts, which were 30% to 44% of games. Ruling a player out is not affected. The cause is `_enter_blowout` in `simulation.py`.
- **Questionable players are treated as playing.** The status reaches the engine but doesn't lower their minutes or add a chance of sitting out.
- **Players without a match are dropped.** A player whose name isn't in the team's game logs, such as a new signing who hasn't played for the team, gets no simulated stats.
- **A big edge may be a model mistake.** Late injury news, a new role or a trade can make the model wrong in ways that more simulated games won't fix.

## Where the code is

| Part | Path |
|---|---|
| Page | `frontend/src/pages/SimulationsPage.tsx` |
| API endpoints | `backend/app/domains/nba/routes.py` |
| Gathering inputs | `backend/app/domains/nba/simulation/assemble.py` |
| Saved runs and summaries | `backend/app/domains/nba/simulation/service.py` |
| Bet pricing | `backend/app/domains/nba/simulation/bets.py` |
| Preparing today's games | `backend/app/domains/nba/simulation/precompute.py` |
| Engine service | `services/nba-simulation/server.py`, `runtime.py` |
| Playing a game | `services/nba-simulation/game_simulation_engine/simulations/simulation.py` |
| Minutes, pace, scoring and the rest | Folders in `services/nba-simulation/game_simulation_engine/` |

To add another engine, see the [engine contract](../../backend/app/domains/nba/simulation/README.md).
