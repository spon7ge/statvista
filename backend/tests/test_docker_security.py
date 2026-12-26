"""Dockerfile and compose files must meet the image security checklist.

The checklist is: non-root USER, a patch-pinned slim or alpine base, no
secrets copied into the build, a .dockerignore that keeps local files out,
and database ports bound to loopback only.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILES = (
    ROOT / "docker" / "Dockerfile.api",
    ROOT / "docker" / "Dockerfile.web",
    ROOT / "docker" / "Dockerfile.odds",
    ROOT / "docker" / "Dockerfile.simulation",
)
COMPOSE_FILES = (
    ROOT / "docker-compose.yml",
    ROOT / "docker-compose.local-db.yml",
)
DATABASE_CONTAINER_PORTS = {"5432", "3306", "6379"}

_FROM_RE = re.compile(r"^FROM\s+(?P<image>\S+)", re.MULTILINE)
_USER_RE = re.compile(r"^USER\s+(?P<user>\S+)", re.MULTILINE)
_IMAGE_RE = re.compile(r"^\s*image:\s*(?P<image>\S+)\s*$", re.MULTILINE)
_QUOTED_RE = re.compile(r"""["'](?P<body>[^"']+)["']""")
_PATCH_RE = re.compile(r"\d+\.\d+\.\d+")
_SECRET_ENV_RE = re.compile(
    r"^(?:ENV|ARG)\s+.*(?:KEY|SECRET|PASSWORD|TOKEN)\s*=\s*\S+",
    re.IGNORECASE,
)

REQUIRED_DOCKERIGNORE_LINES = (
    ".git",
    ".env",
    ".env.*",
    "node_modules",
    "**/.env",
    "**/.env.*",
    "**/node_modules",
)


def _tag(image: str) -> str:
    # python:3.12.15-slim -> 3.12.15-slim; ignore a digest if one is present.
    ref = image.split("@", 1)[0]
    if ":" not in ref:
        return ""
    return ref.rsplit(":", 1)[1]


def _assert_pinned_runtime(image: str, source: str) -> None:
    tag = _tag(image)
    assert tag, f"{source} image {image} has no version tag"
    assert tag != "latest" and "latest" not in tag.split("-"), (
        f"{source} uses floating tag {image}"
    )
    assert "slim" in tag or "alpine" in tag, (
        f"{source} image {image} is not a slim or alpine variant"
    )
    # Postgres releases are MAJOR.MINOR (15.19). Other bases need a patch
    # component so a tag like python:3.12-slim cannot float.
    name = image.split("@", 1)[0].rsplit("/", 1)[-1].split(":", 1)[0]
    if name == "postgres":
        assert re.fullmatch(r"\d+\.\d+-alpine", tag), (
            f"{source} image {image} is not pinned to a Postgres release"
        )
        return
    assert _PATCH_RE.search(tag), (
        f"{source} image {image} is not pinned to a patch version"
    )


def test_dockerfiles_run_as_non_root() -> None:
    for path in DOCKERFILES:
        users = [match.group("user") for match in _USER_RE.finditer(path.read_text())]
        assert users, f"{path.name} has no USER instruction"
        account = users[-1].split(":", 1)[0]
        assert account not in {"root", "0"}, f"{path.name} ends as {users[-1]}"


def test_base_images_are_patch_pinned_slim_or_alpine() -> None:
    for path in DOCKERFILES:
        images = [match.group("image") for match in _FROM_RE.finditer(path.read_text())]
        assert images, f"{path.name} has no FROM"
        for image in images:
            _assert_pinned_runtime(image, path.name)

    for path in COMPOSE_FILES:
        for match in _IMAGE_RE.finditer(path.read_text()):
            _assert_pinned_runtime(match.group("image"), path.name)


def test_dockerfiles_do_not_bake_secrets() -> None:
    for path in DOCKERFILES:
        for line in path.read_text().splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if stripped.startswith(("COPY ", "ADD ")):
                assert ".env" not in stripped, f"{path.name} copies an env file"
            assert not _SECRET_ENV_RE.match(stripped), (
                f"{path.name} bakes a secret into the image: {stripped}"
            )


def test_dockerignore_keeps_local_files_out_of_the_build() -> None:
    lines = {
        line.strip()
        for line in (ROOT / ".dockerignore").read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    missing = [pattern for pattern in REQUIRED_DOCKERIGNORE_LINES if pattern not in lines]
    assert missing == [], f".dockerignore is missing {missing}"
    assert "!**/.env" not in lines and "!.env" not in lines and "!.env.docker.example" not in lines
    for pattern in ("data/", "tml-data/", "backend/tests/"):
        assert pattern in lines, pattern


def _published_port(mapping: str) -> tuple[str | None, str] | None:
    """Return (bind address, container port) for a compose port mapping.

    ``${POSTGRES_PORT:-5433}`` contains a colon, so the container port is the
    last field only. A leading IPv4 address is the bind address.
    """
    if ":" not in mapping or not mapping.rsplit(":", 1)[-1].isdigit():
        return None
    container = mapping.rsplit(":", 1)[-1]
    head = mapping[: -(len(container) + 1)]
    bind: str | None = None
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", head):
        bind = head
    elif re.match(r"\d{1,3}(?:\.\d{1,3}){3}:", head):
        bind = head.split(":", 1)[0]
    return bind, container


def test_published_ports_bind_loopback() -> None:
    """Host ports stay on 127.0.0.1. nginx is the public entry, via a TLS proxy."""
    for path in COMPOSE_FILES:
        for match in _QUOTED_RE.finditer(path.read_text()):
            published = _published_port(match.group("body"))
            if published is None:
                continue
            bind, container = published
            assert bind == "127.0.0.1", (
                f"{path.name} publishes container port {container} "
                f"beyond loopback ({match.group('body')})"
            )


def test_compose_requires_a_database_password() -> None:
    base = (ROOT / "docker-compose.yml").read_text()
    local = (ROOT / "docker-compose.local-db.yml").read_text()
    assert "POSTGRES_PASSWORD:-" not in base
    assert "POSTGRES_PASSWORD:-" not in local
    assert "${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env}" in local
    assert "hoopvista" not in base
    assert "hoopvista" not in local


def test_compose_does_not_use_supabase() -> None:
    for path in COMPOSE_FILES:
        text = path.read_text()
        assert "SUPABASE" not in text
        assert "supabase" not in text


def test_compose_limits_logs_and_checks_api_on_ipv4() -> None:
    text = (ROOT / "docker-compose.yml").read_text()
    local = (ROOT / "docker-compose.local-db.yml").read_text()
    assert "x-logging: &logging" in text
    assert text.count("logging: *logging") == 7
    assert 'max-size: "10m"' in local
    assert text.count("mem_limit: 512m") == 4
    assert local.count("mem_limit: 512m") == 1
    odds = _service_block(text, "odds")
    # league=all starts one subprocess per HTTP scraper. 1536m OOMs that
    # wave once DraftKings and Kalshi actually import and run.
    assert "mem_limit: 3072m" in odds
    assert "http://localhost:8000" not in text
    assert "http://127.0.0.1:8000/api/health" in text

    api = (ROOT / "docker" / "Dockerfile.api").read_text()
    assert "curl" in api
    assert "http://127.0.0.1:8000/api/health" in api
    assert "http://localhost:8000" not in api
    assert "image: redis:7.4.12-alpine" in text
    assert "127.0.0.1:${REDIS_PORT:-6380}:6379" in text
    assert "${REDIS_PASSWORD:?set REDIS_PASSWORD in .env}" in text
    assert "REDIS_PASSWORD:-" not in text
    assert "mem_limit: 384m" in text
    assert "src.odds_api.app:app" in text
    assert "127.0.0.1:${ODDS_API_PORT:-8100}:8100" in text
    assert "${ODDS_API_TOKEN:?set ODDS_API_TOKEN in .env}" in text
    assert "http://127.0.0.1:8100/v1/health" in text
    local_db = (ROOT / "docker-compose.local-db.yml").read_text()
    assert "odds-api:" in local_db
    assert local_db.count("POSTGRES_HOST: postgres") >= 3
    assert local_db.count('POSTGRES_PORT: "5432"') >= 3
    # Forgetting --profile local-db must not start api/odds against a missing DB.
    assert "required: false" not in local_db
    assert local_db.count("required: true") >= 3


def _env_assignment(text: str, name: str) -> str | None:
    """Value of a Dockerfile ``ENV`` assignment, including continued lines.

    ``ENV A=1 \\`` then ``B=2`` is one instruction. A line-anchored search
    would miss every variable after the first.
    """
    match = re.search(
        rf"(?:^ENV\s+|\\\s*\n\s*){re.escape(name)}=(?P<value>\S+)",
        text,
        re.MULTILINE,
    )
    return match.group("value") if match else None


def _compose_default(text: str, name: str) -> str | None:
    """Default inside ``${NAME:-default}`` for one compose environment entry."""
    match = re.search(
        rf"{re.escape(name)}:\s*\$\{{{re.escape(name)}:-(?P<value>[^}}]+)\}}",
        text,
    )
    return match.group("value") if match else None


def test_odds_image_copies_root_requirements_marker() -> None:
    """Scrapers locate the repo by requirements.txt beside src/.

    The odds image copies backend/requirements.txt for pip, which is not
    that marker. Without the root file, every HTTP scraper dies at import
    with "could not find repo root from /app/src/scrapers/...".
    """
    text = (ROOT / "docker" / "Dockerfile.odds").read_text()
    assert re.search(
        r"^COPY(?: --chown=\S+)? requirements\.txt(?: requirements\.txt)?$",
        text,
        re.MULTILINE,
    )


def test_odds_image_installs_scraper_requirements() -> None:
    """DraftKings imports curl_cffi and Kalshi imports cryptography.

    Those live on the host scraper env, not in backend/requirements.txt.
    Installing only the API file makes every DraftKings and Kalshi job
    die at import inside the odds container.
    """
    dockerfile = (ROOT / "docker" / "Dockerfile.odds").read_text()
    assert re.search(
        r"pip install --no-cache-dir .*-r requirements\.txt",
        dockerfile,
    )
    reqs = (ROOT / "requirements.txt").read_text()
    assert re.search(r"^curl_cffi\b", reqs, re.MULTILINE)
    assert re.search(r"^cryptography\b", reqs, re.MULTILINE)


def test_odds_scrape_can_be_switched_off_from_env() -> None:
    """ODDS_SCRAPE_ENABLED=0 keeps the worker up without starting a cycle.

    The site is often not live. Exiting would restart under
    unless-stopped, and a stale .odds-alive stamp would mark the idle
    worker unhealthy.
    """
    compose = (ROOT / "docker-compose.yml").read_text()
    entry = (ROOT / "docker" / "odds-entrypoint.sh").read_text()
    example = (ROOT / ".env.docker.example").read_text()
    readme = (ROOT / "docker" / "README.md").read_text()
    odds = _service_block(compose, "odds")
    assert _compose_default(compose, "ODDS_SCRAPE_ENABLED") == "1"
    assert "ODDS_SCRAPE_ENABLED" in odds
    assert "ODDS_SCRAPE_ENABLED=1" in example
    assert "| `ODDS_SCRAPE_ENABLED` | `1` |" in readme
    assert "sleep infinity" in entry
    loop_at = entry.index("while true; do")
    idle_at = entry.index("sleep infinity")
    assert idle_at < loop_at
    assert "ODDS_SCRAPE_ENABLED" in odds.split("healthcheck:", 1)[1]


def test_odds_interval_defaults_to_ten_minutes() -> None:
    """Sleep between scrape cycles is 10 minutes unless .env overrides it."""
    dockerfile = (ROOT / "docker" / "Dockerfile.odds").read_text()
    compose = (ROOT / "docker-compose.yml").read_text()
    entry = (ROOT / "docker" / "odds-entrypoint.sh").read_text()
    example = (ROOT / ".env.docker.example").read_text()
    readme = (ROOT / "docker" / "README.md").read_text()
    assert _env_assignment(dockerfile, "ODDS_INTERVAL_SECONDS") == "600"
    assert _compose_default(compose, "ODDS_INTERVAL_SECONDS") == "600"
    assert 'interval="${ODDS_INTERVAL_SECONDS:-600}"' in entry
    assert "ODDS_INTERVAL_SECONDS=600" in example
    assert "| `ODDS_INTERVAL_SECONDS` | `600` |" in readme


def test_compose_odds_exclude_matches_image_default() -> None:
    """The odds container must keep PrizePicks on the host.

    Compose overrides the image ENV, so a shorter default here starts the
    browser scraper inside the container.
    """
    image_default = _env_assignment(
        (ROOT / "docker" / "Dockerfile.odds").read_text(),
        "ODDS_EXCLUDE",
    )
    compose_default = _compose_default(
        (ROOT / "docker-compose.yml").read_text(),
        "ODDS_EXCLUDE",
    )
    assert image_default is not None
    assert compose_default == image_default
    assert "nfl_prizepick" in (image_default or "")
    assert "tennis_prizepick" not in (image_default or "")
    for name in (
        "nba_pinnacle",
        "bball_pinnacle",
        "mlb_pinnacle",
        "nfl_pinnacle",
    ):
        assert name in (image_default or "")
    assert "tennis_pinnacle" not in (image_default or "")


def _service_block(text: str, name: str) -> str:
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line == f"  {name}:":
            start = index
            break
    if start is None:
        raise AssertionError(f"compose has no {name} service")
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if re.match(r"  [a-z0-9-]+:$", lines[index]):
            end = index
            break
    return "\n".join(lines[start:end])


def test_stats_service_publishes_nothing_and_uses_the_logging_anchor() -> None:
    """The nightly season-log job has no port. It still rotates logs and stays non-root."""
    text = (ROOT / "docker-compose.yml").read_text()
    block = _service_block(text, "stats")
    assert "ports:" not in block
    assert "logging: *logging" in block
    assert "mem_limit: 512m" in block
    assert "restart: unless-stopped" in block
    assert "stats-entrypoint.sh" in block
    assert "./data/cache:/app/data/cache" in block
    assert "uvicorn" not in block
    assert "disable: true" not in block
    # nba.json mtime stays old in the offseason, on a blocked pull, and after
    # rsync -a. The loop writes .stats-alive when it actually runs.
    assert ".stats-alive" in block
    api = (ROOT / "docker" / "Dockerfile.api").read_text()
    assert "COPY --chown=app:app docker/stats-entrypoint.sh" in api
    users = [match.group("user") for match in _USER_RE.finditer(api)]
    assert users[-1].split(":", 1)[0] == "app"


def test_api_reads_quotes_from_odds_api_on_the_compose_network() -> None:
    """Inside the api container, 127.0.0.1:8100 is the API itself.

    Prop boards stay empty unless compose points ODDS_API_URL at odds-api
    and passes the same bearer token the odds-api service requires.
    """
    block = _service_block((ROOT / "docker-compose.yml").read_text(), "api")
    assert "ODDS_API_URL: http://odds-api:8100" in block
    assert "${ODDS_API_TOKEN:?set ODDS_API_TOKEN in .env}" in block
    assert "odds-api:" in block
    assert "condition: service_healthy" in block


def test_env_docker_example_has_no_usable_database_password() -> None:
    """Copying the example as-is must not start Postgres with a known password."""
    text = (ROOT / ".env.docker.example").read_text()
    assert "POSTGRES_PASSWORD=hoopvista" not in text
    assert "POSTGRES_PASSWORD=replace-with-" in text
    assert "REDIS_PASSWORD=replace-with-" in text
    assert "ODDS_API_TOKEN=replace-with-" in text


def test_nginx_sets_cache_gzip_and_security_headers() -> None:
    text = (ROOT / "docker" / "nginx.conf").read_text()
    assert "gzip on;" in text
    assert "gzip_types" in text
    # Caddy adds Via. nginx gzip_proxied defaults to off, so proxied JS
    # would otherwise leave the origin uncompressed.
    assert "gzip_proxied any;" in text
    assert "client_max_body_size 1m;" in text
    # nba_v1 waits up to 420s for the engine, plus 20s for a free slot.
    # 180s cut the Docker page off while a 2,000-run was still going.
    assert "proxy_read_timeout 450s;" in text
    assert "X-Content-Type-Options" in text
    assert "Referrer-Policy" in text
    assert "X-Frame-Options" in text
    assert "max-age=31536000" in text
    assert "no-cache" in text
    # Caddy terminates TLS. $scheme on port 8080 is always http.
    assert "X-Forwarded-Proto $http_x_forwarded_proto" in text
    assert "X-Forwarded-Proto $scheme" not in text


def test_api_does_not_mount_the_retired_tennis_match_archive() -> None:
    """Tennis is gone, so the API no longer needs the local tml-data archive."""
    block = _service_block((ROOT / "docker-compose.yml").read_text(), "api")
    assert "./tml-data:/app/tml-data:ro" not in block


def test_entrypoints_tell_the_host_to_chown_bind_mounts() -> None:
    """uid 1000 cannot write a root-owned bind mount. World-writable is the wrong fix."""
    for name in ("api-entrypoint.sh", "odds-entrypoint.sh", "stats-entrypoint.sh"):
        text = (ROOT / "docker" / name).read_text()
        assert "chown 1000:1000" in text, name
        assert "chmod a+rwx" not in text, name


def test_readme_documents_postgres_backup_dir_and_retention() -> None:
    text = (ROOT / "docker" / "README.md").read_text()
    assert "/var/backups/statvista" in text
    assert "pg_dump" in text
    assert "-mtime +14" in text
    # dash, the Ubuntu cron shell, ignores a failed pg_dump in a pipeline.
    assert "pipefail" in text


def test_odds_healthcheck_watches_the_scrape_loop_stamp() -> None:
    block = _service_block((ROOT / "docker-compose.yml").read_text(), "odds")
    assert "healthcheck:" in block
    assert ".odds-alive" in block
    entry = (ROOT / "docker" / "odds-entrypoint.sh").read_text()
    assert ".odds-alive" in entry


def test_stats_healthcheck_watches_the_refresh_loop_stamp() -> None:
    entry = (ROOT / "docker" / "stats-entrypoint.sh").read_text()
    assert ".stats-alive" in entry


def test_readme_starts_the_simulation_stack_with_local_postgres() -> None:
    """The short compose command leaves the API unable to reach local Postgres.

    Host uvicorn on 8000 and 8100 also blocks the published ports.
    """
    text = (ROOT / "docker" / "README.md").read_text()
    assert (
        "SIMULATION_ENGINE=nba_v1 docker compose -f docker-compose.yml "
        "-f docker-compose.local-db.yml --profile local-db --profile simulation "
        "up -d --build simulation api web"
    ) in text
    assert "8000" in text and "8100" in text


def test_readme_has_a_vps_deploy_section() -> None:
    text = (ROOT / "docker" / "README.md").read_text()
    assert "## Deploy on a VPS" in text
    # Caddy 2 rejects a site block written on one line.
    assert "example.com { reverse_proxy 127.0.0.1:8080 }" not in text
    assert "example.com {" in text
    assert "encode zstd gzip" in text
    assert "reverse_proxy 127.0.0.1:8080" in text
    assert "PasswordAuthentication no" in text
    assert "PermitRootLogin no" in text
    assert "unattended-upgrades" in text
    assert "chmod 600 .env" in text
    assert "ssh -N -L 5433:127.0.0.1:5433 -L 6380:127.0.0.1:6380" in text
    assert "nba_pinnacle" in text
    assert "git pull && docker compose -f docker-compose.yml -f docker-compose.local-db.yml --profile local-db up -d --build" in text


def test_env_file_is_gitignored() -> None:
    ignored = {
        line.strip()
        for line in (ROOT / ".gitignore").read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    assert ".env" in ignored
