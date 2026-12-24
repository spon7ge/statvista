"""Tests for odds/props scraper runner job selection and execution waves."""

from __future__ import annotations

import os
import threading

import pytest

from src.scrapers.run_all_odds import (
    KNOWN_NAMES,
    job_output_env,
    partition_jobs,
    resolve_jobs,
    run_all,
    run_job,
)


@pytest.fixture(autouse=True)
def scrapers_for_every_league(monkeypatch: pytest.MonkeyPatch):
    """A developer's .env can switch leagues to PropLine. Start with it off."""
    monkeypatch.delenv("ODDS_PROPLINE_LEAGUES", raising=False)


def test_resolve_jobs_default_includes_prizepicks():
    jobs = resolve_jobs()
    names = [j.name for j in jobs]
    assert names == [
        "wnba_novig",
        "wnba_prophetx",
        "wnba_underdog",
        "wnba_draftking",
        "wnba_fanduel",
        "bball_pinnacle",
        "wnba_prizepick",
        "nba_novig",
        "nba_prophetx",
        "nba_underdog",
        "nba_draftking",
        "nba_fanduel",
        "nba_kalshi",
        "nba_polymarket",
        "nba_pinnacle",
        "nba_prizepick",
        "mlb_novig",
        "mlb_prophetx",
        "mlb_underdog",
        "mlb_draftking",
        "mlb_fanduel",
        "mlb_pinnacle",
        "mlb_prizepick",
        "nfl_novig",
        "nfl_prophetx",
        "nfl_underdog",
        "nfl_draftking",
        "nfl_fanduel",
        "nfl_kalshi",
        "nfl_polymarket",
        "nfl_pinnacle",
        "nfl_prizepick",
        "tennis_novig",
        "tennis_prophetx",
        "tennis_underdog",
        "tennis_draftking",
        "tennis_fanduel",
        "tennis_kalshi",
        "tennis_polymarket",
        "tennis_pinnacle",
        "tennis_prizepick",
    ]
    by_name = {j.name: j for j in jobs}
    assert by_name["wnba_prizepick"].module == "src.scrapers.wnba.wnba_prizepick"
    assert by_name["wnba_prizepick"].league == "wnba"
    assert by_name["wnba_draftking"].module == "src.scrapers.wnba.wnba_draftking"
    assert by_name["wnba_fanduel"].module == "src.scrapers.wnba.wnba_fanduel"
    assert by_name["nba_draftking"].module == "src.scrapers.nba.nba_draftking"
    assert by_name["nba_fanduel"].module == "src.scrapers.nba.nba_fanduel"
    assert by_name["nba_kalshi"].module == "src.scrapers.nba.nba_kalshi"
    assert by_name["nba_kalshi"].league == "nba"
    assert by_name["nba_polymarket"].module == "src.scrapers.nba.nba_polymarket"
    assert by_name["nba_polymarket"].league == "nba"
    assert by_name["nba_prizepick"].module == "src.scrapers.nba.nba_prizepick"
    assert by_name["nba_prizepick"].league == "nba"
    assert by_name["mlb_draftking"].module == "src.scrapers.mlb.mlb_draftking"
    assert by_name["mlb_fanduel"].module == "src.scrapers.mlb.mlb_fanduel"
    assert by_name["mlb_prizepick"].module == "src.scrapers.mlb.mlb_prizepick"
    assert by_name["mlb_prizepick"].league == "mlb"
    assert by_name["nfl_fanduel"].module == "src.scrapers.nfl.nfl_fanduel"
    assert by_name["nfl_kalshi"].module == "src.scrapers.nfl.nfl_kalshi"
    assert by_name["nfl_kalshi"].league == "nfl"
    assert by_name["nfl_polymarket"].module == "src.scrapers.nfl.nfl_polymarket"
    assert by_name["nfl_polymarket"].league == "nfl"
    assert by_name["nfl_pinnacle"].module == "src.scrapers.nfl.nfl_pinnacle"
    assert by_name["nfl_prizepick"].module == "src.scrapers.nfl.nfl_prizepick"
    assert by_name["nfl_prizepick"].league == "nfl"
    assert by_name["tennis_novig"].module == "src.scrapers.tennis.tennis_novig"
    assert by_name["tennis_novig"].league == "tennis"
    assert by_name["tennis_kalshi"].module == "src.scrapers.tennis.tennis_kalshi"
    assert by_name["tennis_polymarket"].module == "src.scrapers.tennis.tennis_polymarket"
    assert by_name["tennis_polymarket"].league == "tennis"
    assert by_name["tennis_prophetx"].league == "tennis"
    assert by_name["tennis_underdog"].module == "src.scrapers.tennis.tennis_underdog"
    assert by_name["tennis_draftking"].module == "src.scrapers.tennis.tennis_draftking"
    assert by_name["tennis_fanduel"].module == "src.scrapers.tennis.tennis_fanduel"
    assert by_name["tennis_fanduel"].league == "tennis"
    assert by_name["tennis_prizepick"].module == "src.scrapers.tennis.tennis_prizepick"
    assert by_name["tennis_prizepick"].league == "tennis"
    assert by_name["tennis_pinnacle"].module == "src.scrapers.tennis.tennis_pinnacle"
    assert by_name["tennis_pinnacle"].league == "tennis"


def test_resolve_jobs_league_wnba():
    jobs = resolve_jobs(league="wnba")
    assert all(j.league == "wnba" for j in jobs)
    assert [j.name for j in jobs] == [
        "wnba_novig",
        "wnba_prophetx",
        "wnba_underdog",
        "wnba_draftking",
        "wnba_fanduel",
        "bball_pinnacle",
        "wnba_prizepick",
    ]
    pinnacle = next(j for j in jobs if j.name == "bball_pinnacle")
    assert pinnacle.module == "src.scrapers.wnba.wnba_pinnacle"
    assert pinnacle.env == {"PINNACLE_LEAGUES": "wnba"}


def test_resolve_jobs_league_nba():
    jobs = resolve_jobs(league="nba")
    assert all(j.league == "nba" for j in jobs)
    assert [j.name for j in jobs] == [
        "nba_novig",
        "nba_prophetx",
        "nba_underdog",
        "nba_draftking",
        "nba_fanduel",
        "nba_kalshi",
        "nba_polymarket",
        "nba_pinnacle",
        "nba_prizepick",
    ]
    by_name = {j.name: j for j in jobs}
    assert by_name["nba_novig"].module == "src.scrapers.nba.nba_novig"
    assert by_name["nba_kalshi"].module == "src.scrapers.nba.nba_kalshi"
    assert by_name["nba_polymarket"].module == "src.scrapers.nba.nba_polymarket"
    assert by_name["nba_pinnacle"].module == "src.scrapers.nba.nba_pinnacle"
    assert by_name["nba_draftking"].module == "src.scrapers.nba.nba_draftking"
    assert by_name["nba_fanduel"].module == "src.scrapers.nba.nba_fanduel"


def test_resolve_jobs_league_mlb():
    jobs = resolve_jobs(league="mlb")
    assert [j.name for j in jobs] == [
        "mlb_novig",
        "mlb_prophetx",
        "mlb_underdog",
        "mlb_draftking",
        "mlb_fanduel",
        "mlb_pinnacle",
        "mlb_prizepick",
    ]
    by_name = {j.name: j for j in jobs}
    assert by_name["mlb_draftking"].module == "src.scrapers.mlb.mlb_draftking"
    assert by_name["mlb_fanduel"].module == "src.scrapers.mlb.mlb_fanduel"


def test_resolve_jobs_league_nfl():
    jobs = resolve_jobs(league="nfl")
    assert [j.name for j in jobs] == [
        "nfl_novig",
        "nfl_prophetx",
        "nfl_underdog",
        "nfl_draftking",
        "nfl_fanduel",
        "nfl_kalshi",
        "nfl_polymarket",
        "nfl_pinnacle",
        "nfl_prizepick",
    ]
    assert all(j.league == "nfl" for j in jobs)
    by_name = {j.name: j for j in jobs}
    assert by_name["nfl_kalshi"].module == "src.scrapers.nfl.nfl_kalshi"
    assert by_name["nfl_polymarket"].module == "src.scrapers.nfl.nfl_polymarket"


def test_job_output_env_uses_book_league_props_dir():
    jobs = {j.name: j for j in resolve_jobs()}
    assert job_output_env(jobs["nba_novig"]) == {
        "NOVIG_OUTPUT_DIR": os.path.join("data", "props", "novig", "nba", "props"),
    }
    assert job_output_env(jobs["nfl_underdog"]) == {
        "UNDERDOG_OUTPUT_DIR": os.path.join("data", "props", "underdogs", "nfl", "props"),
    }
    assert job_output_env(jobs["wnba_draftking"]) == {
        "DK_OUTPUT_DIR": os.path.join("data", "props", "draftkings", "wnba", "props"),
    }
    assert job_output_env(jobs["mlb_prizepick"]) == {
        "PRIZEPICKS_OUTPUT_DIR": os.path.join("data", "props", "prizepicks", "mlb", "props"),
    }
    assert job_output_env(jobs["bball_pinnacle"]) == {
        "PINNACLE_OUTPUT_DIR": os.path.join("data", "props", "pinnacle", "wnba", "props"),
    }
    assert job_output_env(jobs["nba_fanduel"]) == {
        "FANDUEL_OUTPUT_DIR": os.path.join("data", "props", "fanduel", "nba", "props"),
    }
    assert job_output_env(jobs["nba_kalshi"]) == {
        "KALSHI_OUTPUT_DIR": os.path.join("data", "props", "kalshi", "nba", "props"),
    }
    assert job_output_env(jobs["nba_polymarket"]) == {
        "POLYMARKET_OUTPUT_DIR": os.path.join("data", "props", "polymarket", "nba", "props"),
    }
    assert job_output_env(jobs["nfl_kalshi"]) == {
        "KALSHI_NFL_OUTPUT_DIR": os.path.join("data", "props", "kalshi", "nfl", "props"),
    }
    assert job_output_env(jobs["nfl_polymarket"]) == {
        "POLYMARKET_OUTPUT_DIR": os.path.join("data", "props", "polymarket", "nfl", "props"),
    }
    assert job_output_env(jobs["tennis_kalshi"]) == {
        "KALSHI_TENNIS_OUTPUT_DIR": os.path.join("data", "props", "kalshi", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_polymarket"]) == {
        "POLYMARKET_OUTPUT_DIR": os.path.join("data", "props", "polymarket", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_novig"]) == {
        "NOVIG_OUTPUT_DIR": os.path.join("data", "props", "novig", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_prophetx"]) == {
        "PROPHETX_OUTPUT_DIR": os.path.join("data", "props", "prophetx", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_underdog"]) == {
        "UNDERDOG_OUTPUT_DIR": os.path.join("data", "props", "underdogs", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_draftking"]) == {
        "DK_OUTPUT_DIR": os.path.join("data", "props", "draftkings", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_fanduel"]) == {
        "FANDUEL_OUTPUT_DIR": os.path.join("data", "props", "fanduel", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_prizepick"]) == {
        "PRIZEPICKS_OUTPUT_DIR": os.path.join("data", "props", "prizepicks", "tennis", "props"),
    }
    assert job_output_env(jobs["tennis_pinnacle"]) == {
        "PINNACLE_OUTPUT_DIR": os.path.join("data", "props", "pinnacle", "tennis", "props"),
    }


def test_run_job_sets_props_directory(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NOVIG_OUTPUT_DIR", raising=False)
    captured: dict[str, str] = {}

    def fake_run(cmd, env, check):
        del cmd, check
        captured.update(env)
        return type("Completed", (), {"returncode": 0})()

    monkeypatch.setattr("src.scrapers.run_all_odds.subprocess.run", fake_run)
    job = next(j for j in resolve_jobs(league="nfl") if j.name == "nfl_novig")
    assert run_job(job) == 0
    assert captured["NOVIG_OUTPUT_DIR"] == os.path.join(
        "data", "props", "novig", "nfl", "props"
    )


def test_kalshi_runs_with_http_books():
    jobs = resolve_jobs(only=["nba_kalshi", "nfl_kalshi", "nba_pinnacle"])
    http_jobs, late_jobs = partition_jobs(jobs)
    assert [j.name for j in http_jobs] == ["nba_kalshi", "nfl_kalshi"]
    assert [j.name for j in late_jobs] == ["nba_pinnacle"]


def test_polymarket_runs_with_http_books():
    jobs = resolve_jobs(only=["nba_polymarket", "nfl_polymarket", "tennis_polymarket", "nba_pinnacle"])
    http_jobs, late_jobs = partition_jobs(jobs)
    assert [j.name for j in http_jobs] == ["nba_polymarket", "nfl_polymarket", "tennis_polymarket"]
    assert [j.name for j in late_jobs] == ["nba_pinnacle"]


def test_resolve_jobs_only_subset():
    jobs = resolve_jobs(only=["mlb_underdog", "wnba_novig"])
    assert [j.name for j in jobs] == ["wnba_novig", "mlb_underdog"]


def test_resolve_jobs_only_unknown_raises():
    with pytest.raises(ValueError, match="Unknown scraper"):
        resolve_jobs(only=["not_a_scraper"])
    assert "wnba_novig" in KNOWN_NAMES
    assert "wnba_draftking" in KNOWN_NAMES
    assert "wnba_fanduel" in KNOWN_NAMES
    assert "wnba_prizepick" in KNOWN_NAMES
    assert "nba_draftking" in KNOWN_NAMES
    assert "nba_fanduel" in KNOWN_NAMES
    assert "nba_polymarket" in KNOWN_NAMES
    assert "nfl_polymarket" in KNOWN_NAMES
    assert "tennis_polymarket" in KNOWN_NAMES
    assert "mlb_draftking" in KNOWN_NAMES
    assert "mlb_fanduel" in KNOWN_NAMES
    assert "mlb_prizepick" in KNOWN_NAMES


def test_resolve_jobs_exclude_prizepicks():
    jobs = resolve_jobs(
        exclude=[
            "wnba_prizepick",
            "nba_prizepick",
            "mlb_prizepick",
            "nfl_prizepick",
            "tennis_prizepick",
        ]
    )
    names = [j.name for j in jobs]
    assert "wnba_prizepick" not in names
    assert "nba_prizepick" not in names
    assert "mlb_prizepick" not in names
    assert "nfl_prizepick" not in names
    assert names == [
        "wnba_novig",
        "wnba_prophetx",
        "wnba_underdog",
        "wnba_draftking",
        "wnba_fanduel",
        "bball_pinnacle",
        "nba_novig",
        "nba_prophetx",
        "nba_underdog",
        "nba_draftking",
        "nba_fanduel",
        "nba_kalshi",
        "nba_polymarket",
        "nba_pinnacle",
        "mlb_novig",
        "mlb_prophetx",
        "mlb_underdog",
        "mlb_draftking",
        "mlb_fanduel",
        "mlb_pinnacle",
        "nfl_novig",
        "nfl_prophetx",
        "nfl_underdog",
        "nfl_draftking",
        "nfl_fanduel",
        "nfl_kalshi",
        "nfl_polymarket",
        "nfl_pinnacle",
        "tennis_novig",
        "tennis_prophetx",
        "tennis_underdog",
        "tennis_draftking",
        "tennis_fanduel",
        "tennis_kalshi",
        "tennis_polymarket",
        "tennis_pinnacle",
    ]


def test_resolve_jobs_exclude_unknown_raises():
    with pytest.raises(ValueError, match="Unknown scraper"):
        resolve_jobs(exclude=["not_a_scraper"])


def test_resolve_jobs_exclude_after_only():
    jobs = resolve_jobs(only=["wnba_novig", "wnba_prizepick"], exclude=["wnba_prizepick"])
    assert [j.name for j in jobs] == ["wnba_novig"]


def test_http_books_run_together_and_browser_books_start_after():
    """Novig, Underdog, and FanDuel overlap. Pinnacle and PrizePicks wait, in that order."""
    lock = threading.Lock()
    http_running = 0
    peak_http = 0
    late_started_during_http = False
    events: list[tuple[str, str]] = []
    http_names = {"nba_novig", "nba_underdog", "wnba_fanduel"}
    started_together = threading.Barrier(len(http_names))

    def fake_run(job, *, python=None):
        del python
        nonlocal http_running, peak_http, late_started_during_http
        late = "pinnacle" in job.name or "prizepick" in job.name
        with lock:
            events.append(("start", job.name))
            if late and http_running > 0:
                late_started_during_http = True
            if not late:
                http_running += 1
                peak_http = max(peak_http, http_running)
        if not late:
            started_together.wait(timeout=2)
            with lock:
                http_running -= 1
                events.append(("end", job.name))
            return 0
        with lock:
            events.append(("end", job.name))
        return 0

    code = run_all(
        only=["nba_novig", "nba_underdog", "nba_pinnacle", "nba_prizepick", "wnba_fanduel"],
        run_job_fn=fake_run,
    )

    assert code == 0
    assert peak_http == 3
    assert late_started_during_http is False
    http_end = max(i for i, (kind, name) in enumerate(events) if kind == "end" and name in http_names)
    pinnacle_start = next(i for i, (kind, name) in enumerate(events) if kind == "start" and name == "nba_pinnacle")
    prizepick_start = next(i for i, (kind, name) in enumerate(events) if kind == "start" and name == "nba_prizepick")
    pinnacle_end = next(i for i, (kind, name) in enumerate(events) if kind == "end" and name == "nba_pinnacle")
    assert pinnacle_start > http_end
    assert prizepick_start > pinnacle_end


def test_fail_fast_skips_browser_books_after_an_http_failure():
    started: list[str] = []

    def fake_run(job, *, python=None):
        del python
        started.append(job.name)
        return 1 if job.name == "nba_novig" else 0

    code = run_all(
        only=["nba_novig", "nba_underdog", "nba_pinnacle", "nba_prizepick"],
        fail_fast=True,
        run_job_fn=fake_run,
    )

    assert code == 1
    assert "nba_underdog" in started
    assert "nba_pinnacle" not in started
    assert "nba_prizepick" not in started


def test_propline_league_runs_one_job_in_place_of_its_scrapers(monkeypatch: pytest.MonkeyPatch):
    before = resolve_jobs()
    monkeypatch.setenv("ODDS_PROPLINE_LEAGUES", "nba")
    assert [j.name for j in resolve_jobs(league="nba")] == ["nba_propline"]
    # The Docker exclude list still names NBA scrapers, and other leagues do not change.
    after = resolve_jobs(exclude=["nba_prizepick", "nba_pinnacle"])
    assert [j for j in after if j.league != "nba"] == [j for j in before if j.league != "nba"]


def test_mlb_and_wnba_propline_jobs_replace_their_scrapers(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ODDS_PROPLINE_LEAGUES", "mlb,wnba")
    assert [j.name for j in resolve_jobs(league="mlb")] == ["mlb_propline"]
    assert [j.name for j in resolve_jobs(league="wnba")] == ["wnba_propline"]


def test_propline_job_passes_its_league_and_writes_no_files(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ODDS_PROPLINE_LEAGUES", "nba")
    commands: list[list[str]] = []

    def fake_run(cmd, env, check):
        del env, check
        commands.append(cmd)
        return type("Completed", (), {"returncode": 0})()

    monkeypatch.setattr("src.scrapers.run_all_odds.subprocess.run", fake_run)
    (job,) = resolve_jobs(league="nba")
    assert job_output_env(job) == {}
    assert run_job(job, python="python") == 0
    assert commands == [["python", "-m", "src.odds.propline", "--league", "nba"]]
