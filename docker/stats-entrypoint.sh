#!/usr/bin/env bash
# Nightly NBA/WNBA season logs, and NFL tables once a week.
# A failed pull logs and waits for the next scheduled run.
set -euo pipefail

cd /app

run_at="${SEASON_LOGS_RUN_AT:-03:00}"
tz="${SEASON_LOGS_TZ:-America/Los_Angeles}"
leagues="${SEASON_LOGS_LEAGUES:-all}"
nfl_weekday="${SEASON_LOGS_NFL_WEEKDAY:-tue}"

case "$run_at" in
  [0-1][0-9]:[0-5][0-9]|2[0-3]:[0-5][0-9]) ;;
  *)
    echo "SEASON_LOGS_RUN_AT must be HH:MM, got: ${run_at}" >&2
    exit 1
    ;;
esac

case "$leagues" in
  nba|wnba|all) ;;
  *)
    echo "SEASON_LOGS_LEAGUES must be nba, wnba, or all, got: ${leagues}" >&2
    exit 1
    ;;
esac

case "$nfl_weekday" in
  mon|tue|wed|thu|fri|sat|sun) ;;
  *)
    echo "SEASON_LOGS_NFL_WEEKDAY must be mon, tue, wed, thu, fri, sat, or sun, got: ${nfl_weekday}" >&2
    exit 1
    ;;
esac

if ! python -m app.jobs.season_logs_schedule --check-tz "$tz"; then
  exit 1
fi

cache=/app/data/cache
if [ ! -d "$cache" ] || [ ! -w "$cache" ]; then
  echo "stats worker: ${cache} is not writable by uid $(id -u)." >&2
  echo "On the host run: mkdir -p data/cache data/props && chown 1000:1000 data/cache data/props" >&2
  exit 1
fi

echo "stats worker: leagues=${leagues} run_at=${run_at} tz=${tz} nfl_weekday=${nfl_weekday}"

# Compose marks the worker unhealthy when this stamp goes stale.
# nba.json is left untouched when the pull is blocked or the league is idle.
alive="${cache}/season_logs/.stats-alive"
mkdir -p "${cache}/season_logs"
touch "$alive"

# The image CMD is uvicorn. This process is the loop, so those args are ignored.
run_job() {
  echo "── season logs $(date -u +%Y-%m-%dT%H:%M:%SZ) ──"
  set +e
  python -m app.jobs.refresh_season_logs --league "$leagues"
  code=$?
  set -e
  if [ "$code" -ne 0 ]; then
    echo "season log refresh failed with exit ${code}; waiting for the next night" >&2
  else
    echo "season log refresh exited ${code}"
  fi
}

run_nfl() {
  echo "── nfl logs $(date -u +%Y-%m-%dT%H:%M:%SZ) ──"
  set +e
  python -m app.jobs.refresh_nfl_logs
  code=$?
  set -e
  if [ "$code" -ne 0 ]; then
    echo "nfl log refresh failed with exit ${code}; waiting for the next week" >&2
  else
    echo "nfl log refresh exited ${code}"
  fi
}

nfl_due() {
  set +e
  python -m app.jobs.season_logs_schedule --is-weekday "$nfl_weekday" "$tz"
  code=$?
  set -e
  if [ "$code" -eq 0 ]; then
    return 0
  fi
  if [ "$code" -ne 1 ]; then
    echo "stats worker: could not check the nfl weekday" >&2
  fi
  return 1
}

# Catch up when the cache was never written or the last good copy is stale.
# Exactly 24h old is not stale; the next scheduled run will refresh it.
nba_json=/app/data/cache/season_logs/nba.json
if [ ! -f "$nba_json" ]; then
  echo "stats worker: ${nba_json} is missing; refreshing now"
  run_job
else
  now=$(date +%s)
  then_ts=$(stat -c %Y "$nba_json")
  age=$((now - then_ts))
  if [ "$age" -gt 86400 ]; then
    echo "stats worker: ${nba_json} is ${age}s old; refreshing now"
    run_job
  fi
fi

# Populate player-profile advanced stats on the first start after an upgrade.
advanced_json=/app/data/cache/season_logs/nba_advanced_seasons.json
if { [ "$leagues" = "all" ] || [ "$leagues" = "nba" ]; } && [ ! -f "$advanced_json" ]; then
  python -m app.jobs.refresh_nba_advanced || echo "NBA advanced stats refresh failed; waiting for the next night" >&2
fi

# Exactly 7 days old is not stale; the next weekday run will refresh it.
nfl_json=/app/data/cache/season_logs/nfl.json
nfl_week=604800
if [ ! -f "$nfl_json" ]; then
  echo "stats worker: ${nfl_json} is missing; refreshing nfl now"
  run_nfl
else
  now=$(date +%s)
  then_ts=$(stat -c %Y "$nfl_json")
  age=$((now - then_ts))
  if [ "$age" -gt "$nfl_week" ]; then
    echo "stats worker: ${nfl_json} is ${age}s old; refreshing nfl now"
    run_nfl
  fi
fi

while true; do
  set +e
  seconds=$(python -m app.jobs.season_logs_schedule --seconds "$run_at" "$tz")
  code=$?
  set -e
  if [ "$code" -ne 0 ]; then
    echo "stats worker: could not compute the next run; sleeping 3600s" >&2
    sleep 3600
    continue
  fi
  case "$seconds" in
    ''|*[!0-9]*)
      echo "stats worker: next run was not a whole number of seconds (${seconds}); sleeping 3600s" >&2
      sleep 3600
      continue
      ;;
  esac
  echo "stats worker: sleeping ${seconds}s until ${run_at} ${tz}"
  sleep "$seconds"
  run_job
  if nfl_due; then
    run_nfl
  fi
  touch "$alive"
done
