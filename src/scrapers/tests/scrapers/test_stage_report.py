"""Stage timing and exit codes shared by the odds scrapers."""

from __future__ import annotations

import time

from src.scrapers.stage_report import StageReport, retry_after_seconds, stage_timer


def test_success_exit_code_is_zero() -> None:
    report = StageReport(book="underdog", league="mlb")
    report.mark_json(ok=True, rows=3)
    report.mark_db(ok=True, rows=3)
    assert report.log_and_exit_code() == 0


def test_database_failure_exit_code_is_nonzero() -> None:
    report = StageReport(book="draftking", league="nfl")
    report.mark_json(ok=True, rows=1)
    report.mark_db(ok=False, rows=0)
    assert report.log_and_exit_code() == 1


def test_stage_timer_records_elapsed() -> None:
    report = StageReport(book="novig", league="wnba")
    with stage_timer(report, "download"):
        time.sleep(0.01)
    assert report.stages_s["download"] >= 0.0


def test_retry_after_uses_header_or_default() -> None:
    class Response:
        headers = {"Retry-After": "2.5"}

    assert retry_after_seconds(Response(), default=1.0) == 2.5
    assert retry_after_seconds(None, default=1.0) == 1.0
