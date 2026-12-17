def test_fetch_latest_prophetx_wnba_reads_wnba(monkeypatch):
    from app.core import odds_snapshots as svc

    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: calls.append((league, kind)) or [],
    )
    assert svc.fetch_latest_prophetx("wnba") == []
    assert calls == [("wnba", "prop")]


def test_fetch_latest_novig_wnba_reads_wnba(monkeypatch):
    from app.core import odds_snapshots as svc

    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: calls.append((league, kind)) or [],
    )
    assert svc.fetch_latest_novig("wnba") == []
    assert calls == [("wnba", "prop")]
