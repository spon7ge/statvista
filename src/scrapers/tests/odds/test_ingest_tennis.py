from datetime import datetime, timezone

from src.odds import ingest


def test_publish_writer_skips_retired_tennis(monkeypatch, caplog):
    seen: list[str] = []

    def fake_publish(league, book, quotes, **_kwargs):
        seen.append(league)
        return []

    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    monkeypatch.setattr(ingest, "publish", fake_publish)
    ingest._publish_writer(
        "tennis",
        "draftkings",
        datetime(2026, 12, 20, tzinfo=timezone.utc),
        kinds=("game",),
        build=lambda _when: [],
    )
    assert seen == []
    assert "odds ingest skipped league=tennis" in caplog.text


def test_publish_writer_still_skips_unknown_league(monkeypatch, caplog):
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    ingest._publish_writer(
        "cricket",
        "draftkings",
        datetime(2026, 12, 20, tzinfo=timezone.utc),
        kinds=("game",),
        build=lambda _when: [],
    )
    assert "odds ingest skipped league=cricket" in caplog.text
