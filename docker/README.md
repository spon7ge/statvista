# Docker

Containerized **statvista** live stack: **web** (React), **api** (FastAPI), **odds-api** (quote reads), **odds** (HTTP scrapers), **stats** (nightly NBA/WNBA season logs), **redis**, and optional **Postgres**.

PrizePicks and Pinnacle scrapers are **not** in Docker — they need Chrome on the host.

## Architecture

```
Browser
  → 127.0.0.1:8080  (nginx: static React, /api → api:8000)
  → 127.0.0.1:8000  (FastAPI docs and health; the site does not use this port)
  → 127.0.0.1:8100  (odds-api: Redis first, Postgres if Redis is empty or down)
  → odds            (loop: Novig, ProphetX, Underdog, books → Postgres and Redis)
  → stats           (nightly NBA/WNBA season logs → data/cache/season_logs)
  → redis           (board projection; Postgres stays authoritative)
  → postgres        (local-db profile)
```

Published ports bind to `127.0.0.1` only. Put a TLS proxy on the host (Caddy, or the platform) in front of `127.0.0.1:8080` before the site is reachable from another machine. The API does not need a public port: nginx already proxies `/api`.

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `web` | `docker/Dockerfile.web` | 127.0.0.1:8080 | React SPA; proxies `/api` to `api` |
| `api` | `docker/Dockerfile.api` | 127.0.0.1:8000 | Live FastAPI (`/api/mlb/*`, `/api/wnba/*`, health, `/docs`) |
| `odds` | `docker/Dockerfile.odds` | — | HTTP odds scrapers every `ODDS_INTERVAL_SECONDS` |
| `stats` | `docker/Dockerfile.api` | — | NBA/WNBA season logs, once a night |
| `simulation` | `docker/Dockerfile.simulation` | 127.0.0.1:8200 | NBA game engine. Profile `simulation`. Off unless `SIMULATION_ENGINE=nba_v1`. |
| `odds-api` | `docker/Dockerfile.api` | 127.0.0.1:8100 | Read-only `/v1` quotes. Health is `/v1/health`. |
| `redis` | `redis:7.4.12-alpine` | 127.0.0.1:6380 | Current-board projection |
| `postgres` | `postgres:15.19-alpine` | 127.0.0.1:5433 | Local DB; first boot applies `src/odds/store/schema.sql` |

## Quick start (local Postgres)

```bash
# Only if you do not already have a .env (this overwrites):
test -f .env || cp .env.docker.example .env
# Replace POSTGRES_PASSWORD, REDIS_PASSWORD, and ODDS_API_TOKEN before starting.
# Compose treats the example placeholders as set, and they are public.
docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db up -d --build
```

Site: http://localhost:8080  
API docs: http://localhost:8000/docs  
Health: http://localhost:8000/api/health

## Deploy on a VPS

Target: one Ubuntu VPS, 8 GB RAM, 2–4 vCPU. Firewall allows 22, 80, and 443 only. Caddy on the host terminates TLS and proxies to `127.0.0.1:8080`. Every compose port stays on loopback.

Create the server with an SSH key. Do not leave password login or root SSH on. Keep the current session open, confirm a second key login works, then lock SSH and turn on automatic security updates:

```bash
# Skip this block if the provider already gave you a sudo user with your key.
# If this session is root, make that user first and give it a sudo password.
sudo adduser --disabled-password --gecos "" deploy
sudo usermod -aG sudo deploy
sudo passwd deploy
sudo mkdir -p /home/deploy/.ssh
sudo cp /root/.ssh/authorized_keys /home/deploy/.ssh/authorized_keys
sudo chown -R deploy:deploy /home/deploy/.ssh
sudo chmod 700 /home/deploy/.ssh
sudo chmod 600 /home/deploy/.ssh/authorized_keys

sudo tee /etc/ssh/sshd_config.d/00-statvista.conf >/dev/null <<'EOF'
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
sudo sshd -t && sudo systemctl reload ssh

sudo apt-get update
sudo apt-get install -y unattended-upgrades
sudo dpkg-reconfigure -f noninteractive unattended-upgrades
```

First boot, from the repo root on the VPS:

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 caddy
sudo ufw allow 22
sudo ufw allow 80
sudo ufw allow 443
sudo ufw enable

test -f .env || cp .env.docker.example .env
# Edit .env: replace POSTGRES_PASSWORD, REDIS_PASSWORD, and ODDS_API_TOKEN.
# Add POLYMARKET_API_KEY, KALSHI_API_KEY_ID, and KALSHI_PRIVATE_KEY if those books should fill.
chmod 600 .env

mkdir -p data/cache data/cache/season_logs data/props
sudo chown -R 1000:1000 data/cache data/props
# stats.nba.com often blocks datacenter IPs. Copy a good pull if the VPS cannot fetch:
#   rsync -az data/cache/season_logs/ user@vps:/opt/statvista/data/cache/season_logs/

docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db up -d --build
```

Caddyfile. Replace `example.com` with the real domain, then reload Caddy. A one-line site block does not parse, and HTTPS will not start without this file:

```
example.com {
	encode zstd gzip
	reverse_proxy 127.0.0.1:8080
}
```

```bash
sudo tee /etc/caddy/Caddyfile >/dev/null <<'EOF'
example.com {
	encode zstd gzip
	reverse_proxy 127.0.0.1:8080
}
EOF
sudo systemctl reload caddy
```

Caddy adds a `Via` header. nginx is set to `gzip_proxied any` so those proxied responses stay compressed. The Caddyfile also enables `encode`.

PrizePicks and Pinnacle stay on your PC. Open the tunnel, then point the PC `.env` at it:

```bash
ssh -N -L 5433:127.0.0.1:5433 -L 6380:127.0.0.1:6380 user@vps
```

```bash
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5433
ODDS_INGEST_ENABLED=1
REDIS_URL=redis://:replace-with-the-vps-redis-password@127.0.0.1:6380/0
```

Percent-encode `@`, `/`, and `#` in the Redis password. Then run the PrizePicks and Pinnacle modules listed above. Redis is required: odds-api lists boards from Redis when that set is non-empty, so a Postgres-only write stays hidden.

Backup, restore, and retention are in **Local Postgres backup**. Dumps live in `/var/backups/statvista`.

Update:

```bash
git pull && docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db up -d --build
```

That recreates containers and keeps the `pgdata` volume. Do not pass `-v`.

Props and Legs stay empty until odds snapshots exist. The `odds` worker fills Novig / ProphetX / Underdog / DraftKings / FanDuel. PrizePicks and Pinnacle still run on the host:

```bash
python -m src.scrapers.nba.nba_prizepick
python -m src.scrapers.mlb.mlb_prizepick
python -m src.scrapers.wnba.wnba_prizepick
python -m src.scrapers.nfl.nfl_prizepick
python -m src.scrapers.nba.nba_pinnacle
python -m src.scrapers.wnba.wnba_pinnacle
python -m src.scrapers.mlb.mlb_pinnacle
python -m src.scrapers.nfl.nfl_pinnacle
```

Apply the odds store once before the first ingest. Safe to re-run:

```bash
PYTHONPATH=. python -m src.odds.store init
```

That uses `DATABASE_URL` or `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`. A brand-new local Postgres also applies `src/odds/store/schema.sql` on first boot. An existing volume does not, so run the command above against it.

## Odds worker

Default command is a loop. NBA and NFL Kalshi (`nba_kalshi`, `nfl_kalshi`) run with the other HTTP books and write `data/props/kalshi/{league}/props`. NBA and NFL Polymarket (`nba_polymarket`, `nfl_polymarket`) write `data/props/polymarket/{league}/props` and `.../team`. Those jobs need `POLYMARKET_API_KEY` in the repo-root `.env` and fail closed without it.

```text
python -m src.scrapers.run_all_odds --league all --exclude wnba_prizepick,nba_prizepick,mlb_prizepick,nfl_prizepick,nba_pinnacle,bball_pinnacle,mlb_pinnacle,nfl_pinnacle
```

| Variable | Default | Meaning |
|----------|---------|---------|
| `ODDS_WRITE_DB` | off | Set to `1` to upsert snapshots. Leave unset until the database is ready. |
| `ODDS_LEAGUE` | `all` | `wnba`, `nba`, `mlb`, `nfl`, or `all` |
| `ODDS_EXCLUDE` | `wnba_prizepick,nba_prizepick,mlb_prizepick,nfl_prizepick,nba_pinnacle,bball_pinnacle,mlb_pinnacle,nfl_pinnacle` | Names skipped each cycle |
| `ODDS_PROPLINE_LEAGUES` | blank | Leagues that read PropLine in place of their scrapers. `nba`, `nfl`, `mlb`, and `wnba` are supported. Recreate `odds` and `api` after changing it. |
| `PROPLINE_API_KEY` | required with `ODDS_PROPLINE_LEAGUES` | PropLine key. The job fails closed without it. |
| `ODDS_SCRAPE_ENABLED` | `1` | `0`, `false`, `no`, or `off` leaves the worker idle. Changing it needs a container recreate. |
| `ODDS_INTERVAL_SECONDS` | `600` | Sleep between cycles |
| `REDIS_PASSWORD` | required | Redis auth. No default. Encode `@`, `/`, and `#` in `REDIS_URL`. |
| `REDIS_PORT` | `6380` | Host port, bound to 127.0.0.1. Containers use `redis:6379`. |
| `REDIS_URL` | unset | Set to publish boards. Unset keeps the worker on Postgres only. Host example: `redis://:<password>@127.0.0.1:6380/0`. |
| `ODDS_REDIS_PREFIX` | `odds:v1:` | Redis key prefix for boards. |
| `ODDS_INGEST_ENABLED` | `1` in the odds container, `0` in code | `1` writes the normalized store. |
| `ODDS_HISTORY_RETENTION_DAYS` | `365` | `maintain` deletes older `quote_history` rows. |
| `ODDS_STALE_AFTER_SECONDS` | `900` | Older boards are served with `stale: true`. |
| `ODDS_API_TOKEN` | required in compose | Bearer token for `/v1` except `/v1/health`. Unset outside compose turns auth off. |
| `ODDS_API_PORT` | `8100` | Host port, bound to 127.0.0.1. |
| `ODDS_API_URL` | `http://127.0.0.1:8100` | Where the backend reads quotes. |
| `ODDS_API_TIMEOUT_SECONDS` | `3` | Backend timeout for an odds API call. |
| `POLYMARKET_API_KEY` | required for Polymarket jobs | NBA and NFL Polymarket scrapers. Missing key fails those jobs closed. |

### PropLine in place of the scrapers

Set `ODDS_PROPLINE_LEAGUES=nba,nfl,mlb,wnba` and `PROPLINE_API_KEY` in `.env`, then run `docker compose up -d --force-recreate odds api`. Each cycle makes one PropLine request per league and stores every book from it. Those leagues' scrapers do not run, including the PrizePicks and Pinnacle ones, so stop any copy of those running on the host. Team lines then come from the odds API and not from `data/props/{book}/{league}/team`. Caesars is skipped on plans that do not return it.

To go back, blank `ODDS_PROPLINE_LEAGUES` and recreate the same two services.

One request per league per cycle is at most 576 a day for NBA, NFL, MLB, and WNBA at the default interval. The free plan allows 1,000. Only main lines are stored. Alternate lines and PrizePicks demons and goblins are skipped.

To see what a run would store without saving it:

```bash
python -m src.odds.propline --league nba --dry-run
```

One-shot (no loop):

```bash
docker compose run --rm --entrypoint python odds -m src.scrapers.run_all_odds --exclude wnba_prizepick,nba_prizepick,mlb_prizepick,nfl_prizepick,nba_pinnacle,bball_pinnacle,mlb_pinnacle,nfl_pinnacle
```

## Season logs

`stats` rewrites `data/cache/season_logs/{nba,wnba}.json` every night and writes last season to `{league}_prev.json` only when that file is missing or its season label changed. The API reads both files and does not call stats.nba.com during a page request. The current file still carries `player_base_prev` for a night when the prev pull fails. The API image healthcheck is replaced: this service is healthy when `season_logs/.stats-alive` is newer than 36 hours. A blocked pull or an idle offseason keeps the last good `nba.json`, so that file's timestamp is not the health signal.

stats.nba.com often blocks cloud and datacenter IPs. Run the pull on your own machine, or in Docker on that machine. A blocked pull keeps the last good file.

The NBA simulation service reads `services/nba-simulation/data/`. That folder is not in git. Refresh it on your own machine, then copy it over:

```bash
cd services/nba-simulation
python refresh_data.py
# Keep it current after games finish:
python nightly.py
rsync -az data/ user@vps:/opt/statvista/services/nba-simulation/data/
```

The service watches the gamelog file and reloads without a restart. If the last game in that data is more than 3 days behind, it logs a warning and the page shows the data date in gold.

Start the engine only when you mean to. Stop any host process already listening on `8000` or `8100` first. Local Postgres needs the local-db compose file:

```bash
SIMULATION_ENGINE=nba_v1 docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db --profile simulation up -d --build simulation api web
```

nginx waits 450 seconds for `/api`, which covers a 2,000-run plus the API's 20-second slot wait.

| Variable | Default | Meaning |
|----------|---------|---------|
| `SEASON_LOGS_RUN_AT` | `03:00` | Local time of the nightly pull, `HH:MM` |
| `SEASON_LOGS_TZ` | `America/Los_Angeles` | IANA timezone for `SEASON_LOGS_RUN_AT` |
| `SEASON_LOGS_LEAGUES` | `all` | `nba`, `wnba`, or `all` |
| `SEASON_LOGS_NFL_WEEKDAY` | `tue` | Weekday for the NFL pull, at `SEASON_LOGS_RUN_AT` |

On start, the container runs the NBA/WNBA pull if `nba.json` is missing or older than 24 hours, and the NFL pull if `nfl.json` is missing or older than 7 days. It then sleeps until the next `SEASON_LOGS_RUN_AT`. NBA and WNBA run every night. NFL runs on `SEASON_LOGS_NFL_WEEKDAY`. A failed run logs and waits for the next scheduled time.

```bash
PYTHONPATH=backend:. python -m app.jobs.refresh_nfl_logs
```

One shot, from the repo root, without Docker:

```bash
PYTHONPATH=backend:. python -m app.jobs.refresh_season_logs --league all
```

Add `--force-prev` to re-pull last season even when `{league}_prev.json` already matches.

## Compose profiles

| Profile | Extra services | Use case |
|---------|----------------|----------|
| *(default)* | `web`, `api`, `odds` | Reads `POSTGRES_*` from `.env` |
| `local-db` | `postgres` | Add `-f docker-compose.local-db.yml`. Postgres on 127.0.0.1:5433 |
| `simulation` | `simulation` | NBA engine on 127.0.0.1:8200. Start with local-db plus `--profile simulation` and `SIMULATION_ENGINE=nba_v1`. |

## Volumes

| Mount | Service | Purpose |
|-------|---------|---------|
| `pgdata` | postgres | Persistent local database |
| `./src/odds/store` | postgres | `schema.sql` on first boot |
| `./data/cache` | api, stats | ESPN / outbound HTTP cache, and `season_logs/` |
| `./data/props` | odds | Scraper JSON output |

`api`, `odds`, and `stats` run as uid 1000. Those two directories have to be writable by that user. If a container exits saying the mount is not writable:

```bash
mkdir -p data/cache data/props
chown 1000:1000 data/cache data/props
```

## Local Postgres backup

Dump from the running container into `/var/backups/statvista`, outside the git checkout. Keep 14 days.

```bash
sudo mkdir -p /var/backups/statvista
sudo chown "$USER":"$USER" /var/backups/statvista
set -a && source .env && set +a
dump="/var/backups/statvista/pg-$(date -u +%F).sql.gz"
if ! bash -o pipefail -c 'docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" | gzip > "$0"' "$dump"; then
  rm -f "$dump"
  echo "pg_dump failed" >&2
  exit 1
fi
find /var/backups/statvista -name 'pg-*.sql.gz' -mtime +14 -delete
```

`pipefail` is required. Without it, a failed `pg_dump` still lets `gzip` write a tiny file, and the 14-day cleanup can leave only those bad dumps. Ubuntu cron runs `sh`, which has no `pipefail`, so the cron line calls `bash`.

Daily cron, from the repo root:

```cron
15 4 * * * cd /opt/statvista && set -a && . ./.env && set +a && dump="/var/backups/statvista/pg-$(date -u +\%F).sql.gz" && bash -o pipefail -c 'docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" | gzip > "$0"' "$dump" && find /var/backups/statvista -name 'pg-*.sql.gz' -mtime +14 -delete || { rm -f "$dump"; exit 1; }
```

Restore into a second database so the check does not touch the live one:

```bash
gunzip -c /var/backups/statvista/pg-YYYY-MM-DD.sql.gz > /tmp/pgdata.sql
docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db exec -T postgres \
  psql -U "$POSTGRES_USER" -d postgres -c "CREATE DATABASE statvista_restore"
docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db exec -T postgres \
  psql -U "$POSTGRES_USER" -d statvista_restore < /tmp/pgdata.sql
docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db exec -T postgres \
  psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE statvista_restore"
```

The dump contains the database. Keep it out of git.

## Frontend without Docker

`cd frontend && npm run dev` still proxies `/api` → `localhost:8000`. You can run only `api` and `postgres` and keep Vite on the host.

## Image security

`api`, `web`, and `odds` run as an unprivileged user (`app` or `nginx`). The official Postgres image starts as root so it can fix the data volume, then drops to the `postgres` user. Postgres is published on `127.0.0.1` only; the API and odds worker reach it on the compose network.

Secrets stay out of the image. `.dockerignore` excludes `.git`, `.env`, and `node_modules`. Put keys in `.env` and let compose inject them at runtime.

Base images are patch-pinned slim or alpine tags. After a rebuild, scan with `docker scout cves <image>`, `trivy image <image>`, or `grype <image>`, and review layers with `docker history <image>`.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Bind for 127.0.0.1:8000 failed: port is already allocated | Another process or container owns 8000. Set `API_PORT=8001` in `.env` and start again with `-f docker-compose.local-db.yml --profile local-db`. The site on 8080 still talks to the API inside Docker. |
| `set POSTGRES_PASSWORD in .env` | Copy `.env.docker.example` to `.env` and set `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`. |
| `data/cache is not writable` | `mkdir -p data/cache data/props && chown 1000:1000 data/cache data/props` |
| `could not translate host name "host.docker.internal"` | Host scrapers must use `localhost:5433` in `.env` (see `.env.docker.example`). Recreate api/odds after changing compose so containers use the `postgres` hostname. |
| API `503` / DB host not found | Start with `-f docker-compose.local-db.yml --profile local-db` so containers use host `postgres` and port `5432` |
| SSL error locally | Host scrapers use `127.0.0.1` and `POSTGRES_PORT` with no SSL |
| Props/Legs empty | Wait for an `odds` cycle; run PrizePicks and Pinnacle on the host |
| PrizePicks or Pinnacle in the odds container | Leave `ODDS_EXCLUDE` as-is; run those modules locally |
