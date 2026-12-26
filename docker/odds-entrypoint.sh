#!/usr/bin/env bash
# Loop PropLine pulls into Postgres and Redis. Book scrapers are not started.
set -euo pipefail

cd /app

# 0 / false / no / off leaves the process idle. Exiting would restart the
# container under restart: unless-stopped.
scrape="${ODDS_SCRAPE_ENABLED:-1}"
case "$(printf '%s' "$scrape" | tr '[:upper:]' '[:lower:]')" in
  0|false|no|off)
    echo "odds worker: PropLine off (ODDS_SCRAPE_ENABLED=${scrape}). Set it to 1 and recreate the container to resume."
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

if [ -z "${PROPLINE_API_KEY:-}" ]; then
  echo "PROPLINE_API_KEY is not set" >&2
  exit 1
fi

league_filter="${ODDS_LEAGUE:-all}"
case "$league_filter" in
  all|nba|nfl|mlb|wnba) ;;
  *)
    echo "ODDS_LEAGUE must be all, nba, nfl, mlb, or wnba, got: ${league_filter}" >&2
    exit 1
    ;;
esac

# Comma-separated leagues. Blank would leave the boards empty, so Docker
# defaults to every PropLine league this site serves.
raw_leagues="${ODDS_PROPLINE_LEAGUES:-nba,nfl,mlb,wnba}"
leagues=()
IFS=',' read -r -a requested <<< "$raw_leagues"
for item in "${requested[@]}"; do
  name="$(printf '%s' "$item" | tr '[:upper:]' '[:lower:]' | tr -d '[:space:]')"
  [ -z "$name" ] && continue
  case "$name" in
    nba|nfl|mlb|wnba) ;;
    *)
      echo "ODDS_PROPLINE_LEAGUES has unsupported league: ${name}" >&2
      exit 1
      ;;
  esac
  if [ "$league_filter" != "all" ] && [ "$name" != "$league_filter" ]; then
    continue
  fi
  leagues+=("$name")
done

if [ "${#leagues[@]}" -eq 0 ]; then
  echo "No PropLine leagues selected. Set ODDS_PROPLINE_LEAGUES or ODDS_LEAGUE." >&2
  exit 1
fi

props=/app/data/props
if [ ! -d "$props" ] || [ ! -w "$props" ]; then
  echo "odds worker: ${props} is not writable by uid $(id -u)." >&2
  echo "On the host run: mkdir -p data/cache data/props && chown 1000:1000 data/cache data/props" >&2
  exit 1
fi

echo "odds worker: propline leagues=${leagues[*]} interval=${interval}s"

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
  echo "── propline $(date -u +%Y-%m-%dT%H:%M:%SZ) ──"
  failed=0
  for name in "${leagues[@]}"; do
    set +e
    python -m src.odds.propline --league "$name"
    code=$?
    set -e
    if [ "$code" -ne 0 ]; then
      echo "propline ${name} failed with exit ${code}" >&2
      failed=1
    fi
  done
  if [ "$failed" -ne 0 ]; then
    echo "propline cycle had failures; sleeping ${interval}s" >&2
  else
    echo "propline cycle ok; sleeping ${interval}s"
  fi
  touch "$alive"
  sleep "$interval"
done
