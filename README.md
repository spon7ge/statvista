# statvista

statvista is a research site for **MLB**, **WNBA**, **NBA**, and **NFL**. It shows today’s games and a prop board: one book’s line next to the other books on that same number, with implied probability and recent hit rates (L5, L10, L15, and head-to-head).

MLB, WNBA, and NBA have a games slate and a game page. NFL is props only.

**Status:** Not publicly deployed. Run it locally.

Research only — not a betting ticket. Sports betting involves risk.

---

## Run it

Needs **Python 3**, **Node.js**, and two terminals. The site proxies `/api` to port 8000.

### API

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=..:. uvicorn app.main:app --reload --port 8000
```

Games load from public APIs. Props read odds snapshots from Postgres — put `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` in a repo-root `.env` when you want those boards filled.

NBA simulations stay off until you set `SIMULATION_ENGINE`. [How simulations work](docs/simulations/README.md) explains the whole feature. To run the real engine locally without Docker:

```bash
cd services/nba-simulation
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# data/ is not in git. Copy a refresh in, or run: python refresh_data.py
# Nightly: python nightly.py
PYTHONPATH=. uvicorn server:app --host 127.0.0.1 --port 8200
```

Then start the API with `SIMULATION_ENGINE=nba_v1` and `SIMULATION_ENGINE_URL=http://127.0.0.1:8200`.

### Site

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). `/` lands on the MLB slate. API docs: [http://localhost:8000/docs](http://localhost:8000/docs).

### Docker

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/). From the repo root:

```bash
test -f .env || cp .env.docker.example .env
# Replace POSTGRES_PASSWORD, REDIS_PASSWORD, ODDS_API_TOKEN, and PROPLINE_API_KEY in .env first.
chmod 600 .env
docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db up -d --build
```

Site: [http://127.0.0.1:8080](http://127.0.0.1:8080). Details: [docker/README.md](docker/README.md).

---

## Screenshots

NBA games:

![NBA Games](assets/screenshots/nba-games.png)

NBA props:

![NBA Props](assets/screenshots/nba-props.png)

NBA game:

![NBA game](assets/screenshots/nba-game.png)
