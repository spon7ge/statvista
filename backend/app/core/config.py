import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from repo root (two levels above backend/)
_REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(_REPO_ROOT / ".env")

REPO_ROOT = _REPO_ROOT
DATA_DIR = REPO_ROOT / "data" / "props"

BOOK_FILE_BASE: dict[str, str] = {
    "prizepicks": "prizepicks",
    "underdog": "underdog",
    "draftkings": "draftKings",
    "betr": "betr",
}

VALID_LEG_COUNTS = {2, 3, 5, 6}

DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]


def parse_cors_origins(raw: str | None) -> list[str]:
    """Parse a comma-separated CORS origin list; empty/missing uses defaults."""
    if raw is None:
        return list(DEFAULT_CORS_ORIGINS)
    origins = [part.strip() for part in raw.split(",") if part.strip()]
    return origins or list(DEFAULT_CORS_ORIGINS)


CORS_ORIGINS = parse_cors_origins(os.environ.get("CORS_ORIGINS"))

# Leagues whose odds come from PropLine. The odds worker reads the same variable.
ODDS_PROPLINE_LEAGUES: frozenset[str] = frozenset(
    part.strip().lower()
    for part in os.environ.get("ODDS_PROPLINE_LEAGUES", "").split(",")
    if part.strip()
)

# Read-only odds API. The backend does not open book or third-party odds connections.
ODDS_API_URL: str = os.environ.get("ODDS_API_URL", "http://127.0.0.1:8100").rstrip("/")
ODDS_API_TOKEN: str | None = os.environ.get("ODDS_API_TOKEN") or None
if ODDS_API_TOKEN:
    ODDS_API_TOKEN = ODDS_API_TOKEN.strip().strip("'").strip('"') or None
try:
    ODDS_API_TIMEOUT_SECONDS = float(os.environ.get("ODDS_API_TIMEOUT_SECONDS", "3"))
except ValueError:
    ODDS_API_TIMEOUT_SECONDS = 3.0

_KNOWN_SIMULATION_ENGINES = frozenset({"off", "placeholder", "nba_v1"})
SIMULATION_ENGINE_URL = (
    os.environ.get("SIMULATION_ENGINE_URL") or "http://127.0.0.1:8200"
).rstrip("/")


def parse_simulation_engine(raw: str | None) -> str:
    """Return a known engine name. Unknown values stop the API at startup."""
    value = (raw or "off").strip().lower() or "off"
    if value not in _KNOWN_SIMULATION_ENGINES:
        known = ", ".join(sorted(_KNOWN_SIMULATION_ENGINES))
        raise RuntimeError(
            f"Unknown SIMULATION_ENGINE={value!r}. Use one of: {known}."
        )
    return value


SIMULATION_ENGINE = parse_simulation_engine(os.environ.get("SIMULATION_ENGINE"))


def parse_simulation_flag(raw: str | None) -> bool:
    """Visitor simulation flags stay off unless the value is an explicit on."""
    value = (raw or "").strip().lower()
    return value in {"1", "true", "yes", "on"}


SIMULATION_CUSTOM_RUNS = parse_simulation_flag(os.environ.get("SIMULATION_CUSTOM_RUNS"))
SIMULATION_GAME_BETS = parse_simulation_flag(os.environ.get("SIMULATION_GAME_BETS"))
