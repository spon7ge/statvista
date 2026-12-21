"""Repo-root lookup used by nested odds scrapers at import time."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.scrapers.mlb.paths import repo_root as mlb_repo_root
from src.scrapers.nba.paths import repo_root as nba_repo_root

REPO = Path(__file__).resolve().parents[4]


def test_nba_repo_root_from_scraper_module():
    start = REPO / "src" / "scrapers" / "nba" / "nba_novig.py"
    assert nba_repo_root(start) == REPO


def test_mlb_repo_root_from_scraper_module():
    start = REPO / "src" / "scrapers" / "mlb" / "mlb_novig.py"
    assert mlb_repo_root(start) == REPO


def test_nba_repo_root_from_odds_image_layout(tmp_path: Path):
    """The odds image WORKDIR is /app with src/ beside requirements.txt.

    backend/requirements.txt alone is not the marker. Scrapers import-fail
    with "could not find repo root" when the root file is missing.
    """
    app = tmp_path / "app"
    scraper = app / "src" / "scrapers" / "nba" / "nba_novig.py"
    scraper.parent.mkdir(parents=True)
    scraper.write_text("# scraper\n")
    (app / "src").mkdir(exist_ok=True)
    backend_reqs = app / "backend" / "requirements.txt"
    backend_reqs.parent.mkdir()
    backend_reqs.write_text("fastapi\n")

    with pytest.raises(RuntimeError, match="could not find repo root"):
        nba_repo_root(scraper)

    (app / "requirements.txt").write_text("pandas\n")
    assert nba_repo_root(scraper) == app
