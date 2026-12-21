#!/usr/bin/env bash
# Loop HTTP odds scrapers. PrizePicks and Pinnacle stay on the host.
set -euo pipefail

cd /app

# 0 / false / no / off leaves the process idle. Exiting would restart the
# container under restart: unless-stopped.
scrape="${ODDS_SCRAPE_ENABLED:-1}"
case "$(printf '%s' "$scrape" | tr '[:upper:]' '[:lower:]')" in
  0|false|no|off)
    echo "odds worker: scraping off (ODDS_SCRAPE_ENABLED=${scrape}). Set it to 1 and recreate the container to resume."
    exec sleep infinity
    ;;
esac

interval="${ODDS_INTERVAL_SECONDS:-600}"
case "$interval" in
  ''|*[!0-9]*)
    echo "ODDS_INTERVAL_SECONDS must be a positive integer, got: ${interval}" >&2
    exit 1
    ;;
esac
if [ "$interval" -le 0 ]; then
  echo "ODDS_INTERVAL_SECONDS must be > 0" >&2
  exit 1
fi

league="${ODDS_LEAGUE:-all}"
exclude="${ODDS_EXCLUDE:-wnba_prizepick,nba_prizepick,mlb_prizepick,nfl_prizepick,tennis_prizepick,nba_pinnacle,bball_pinnacle,mlb_pinnacle,nfl_pinnacle,tennis_pinnacle}"

props=/app/data/props
if [ ! -d "$props" ] || [ ! -w "$props" ]; then
  echo "odds worker: ${props} is not writable by uid $(id -u)." >&2
  echo "On the host run: mkdir -p data/cache data/props && chown 1000:1000 data/cache data/props" >&2
  exit 1
fi

echo "odds worker: league=${league} exclude=${exclude} interval=${interval}s"

# Compose marks the worker unhealthy when this stamp goes stale.
alive="${props}/.odds-alive"
touch "$alive"

python -m src.odds.store init

# History prune is cheap, but once a day is enough. A failed maintain leaves
# the stamp alone so the next cycle retries. The check also runs inside the
# loop, so a process that stays up past 24 hours still prunes.
maybe_maintain() {
  stamp="${props}/.odds-maintain"
  now=$(date +%s)
  if [ -f "$stamp" ]; then
    then_ts=$(stat -c %Y "$stamp")
    if [ $((now - then_ts)) -lt 86400 ]; then
      return 0
    fi
  fi
  if python -m src.odds.ingest maintain; then
    touch "$stamp"
  else
    echo "odds maintain failed; will retry on the next cycle" >&2
  fi
}

maybe_maintain

while true; do
  maybe_maintain
  echo "── odds scrape $(date -u +%Y-%m-%dT%H:%M:%SZ) ──"
  set +e
  python -m src.scrapers.run_all_odds --league "$league" --exclude "$exclude"
  code=$?
  set -e
  if [ "$code" -ne 0 ]; then
    echo "odds scrape failed with exit ${code}; sleeping ${interval}s" >&2
  else
    echo "odds scrape exited ${code}; sleeping ${interval}s"
  fi
  touch "$alive"
  sleep "$interval"
done
