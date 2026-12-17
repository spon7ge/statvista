"""Guest Arcadia HTTP fetch used by every Pinnacle league scraper."""

from __future__ import annotations

from src.scrapers.pinnacle_arcadia import (
    MatchupCapture,
    absorb_matchup_bodies,
    build_game_record,
    collect_games,
    remember_guest_headers,
)


class _Scraper:
    def __init__(self) -> None:
        self.league = "mlb"
        self.parallel_workers = 4
        self.browser_calls: list[str] = []

    def props_from_arcadia_arrays(self, straight, related):
        return [{"stat": "hits", "line": straight[0]["prices"][0]["price"]}]

    def team_markets_from_arcadia_arrays(self, straight, related, matchup_id, participants):
        return {"moneyline": [{"teams": list(participants)}]}

    def scrape_matchup_via_browser(self, driver, url):
        self.browser_calls.append(url)
        return {"source_url": url, "props": [], "team_markets": {}, "via": "browser"}

    def _scrape_games_sequential(self, urls):
        self.browser_calls.extend(urls)
        return [{"source_url": url, "via": "batch"} for url in urls]


def test_remember_guest_headers_keeps_api_key_and_drops_hop_headers() -> None:
    dest: dict[str, str] = {}
    remember_guest_headers(
        dest,
        {
            "X-API-Key": "guest-key",
            "Host": "guest.api.arcadia.pinnacle.com",
            "content-length": "0",
            ":path": "/0.1/leagues/246/matchups",
        },
    )
    assert dest == {"X-API-Key": "guest-key"}


def test_absorb_matchup_bodies_keeps_straight_until_related_arrives() -> None:
    state = MatchupCapture()
    bodies = {
        "s": [{"matchupId": 9, "type": "moneyline"}],
        "r": [{"id": 9, "type": "matchup"}],
    }

    def load(request_id: str):
        return bodies[request_id]

    absorb_matchup_bodies(
        state,
        {"s": "https://guest.api.arcadia.pinnacle.com/0.1/matchups/9/markets/related/straight"},
        "9",
        load,
    )
    assert state.straight and not state.ready
    absorb_matchup_bodies(
        state,
        {"r": "https://guest.api.arcadia.pinnacle.com/0.1/matchups/9/related"},
        "9",
        load,
    )
    assert state.ready
    assert state.related[0]["type"] == "matchup"


def test_collect_games_fetches_straight_and_related_over_http(monkeypatch) -> None:
    scraper = _Scraper()
    seen: list[str] = []

    def fake_fetch(headers, url):
        seen.append(url)
        if url.endswith("/markets/related/straight?brandId=0"):
            return 200, [{"matchupId": 42, "type": "total", "prices": [{"price": -110}]}]
        return 200, [
            {
                "id": 42,
                "type": "matchup",
                "startTime": "2026-07-01T23:00:00Z",
                "participants": [
                    {"name": "Away Team", "alignment": "away"},
                    {"name": "Home Team", "alignment": "home"},
                ],
            }
        ]

    monkeypatch.setattr("src.scrapers.pinnacle_arcadia._fetch_json", fake_fetch)
    monkeypatch.delenv("PINNACLE_HTTP", raising=False)

    games, stats = collect_games(
        scraper,
        ["https://www.pinnacle.com/en/baseball/mlb/away-vs-home/42/"],
        guest_headers={"X-API-Key": "guest-key"},
        parse_url=lambda url: ("42", "away-vs-home"),
    )

    assert scraper.browser_calls == []
    assert any("/matchups/42/markets/related/straight" in url for url in seen)
    assert any(url.endswith("/matchups/42/related?brandId=0") for url in seen)
    assert games[0]["matchup_id"] == 42
    assert games[0]["participants"] == ["Away Team", "Home Team"]
    assert games[0]["props"][0]["stat"] == "hits"
    assert stats.mode == "http"
    assert stats.http_ok == 1
    assert stats.http_fallback == 0


def test_collect_games_uses_browser_when_http_misses(monkeypatch) -> None:
    scraper = _Scraper()

    def fake_fetch(headers, url):
        return 403, None

    monkeypatch.setattr("src.scrapers.pinnacle_arcadia._fetch_json", fake_fetch)
    monkeypatch.setattr(
        "src.scrapers.pinnacle_arcadia._build_driver",
        lambda scraper: object(),
    )
    monkeypatch.setattr(
        "src.scrapers.pinnacle_arcadia._quit_driver",
        lambda driver: None,
    )

    games, stats = collect_games(
        scraper,
        ["https://www.pinnacle.com/en/baseball/mlb/away-vs-home/42/"],
        guest_headers={"X-API-Key": "guest-key"},
        parse_url=lambda url: ("42", "away-vs-home"),
    )

    assert scraper.browser_calls == [
        "https://www.pinnacle.com/en/baseball/mlb/away-vs-home/42/"
    ]
    assert games[0]["via"] == "browser"
    assert stats.mode == "mixed"
    assert stats.http_fallback == 1


def test_collect_games_stays_on_chrome_when_http_is_disabled(monkeypatch) -> None:
    scraper = _Scraper()
    monkeypatch.setenv("PINNACLE_HTTP", "0")

    games, stats = collect_games(
        scraper,
        ["https://www.pinnacle.com/en/baseball/mlb/away-vs-home/42/"],
        guest_headers={"X-API-Key": "guest-key"},
        parse_url=lambda url: ("42", "away-vs-home"),
    )

    assert games == [
        {
            "source_url": "https://www.pinnacle.com/en/baseball/mlb/away-vs-home/42/",
            "via": "batch",
        }
    ]
    assert stats.mode == "browser"
    assert stats.http_ok == 0


def test_build_game_record_reads_league_parsers() -> None:
    game = build_game_record(
        _Scraper(),
        game_url="https://www.pinnacle.com/en/baseball/mlb/away-vs-home/7/",
        current_url="https://www.pinnacle.com/en/baseball/mlb/away-vs-home/7/",
        matchup_id="7",
        slug="away-vs-home",
        straight=[{"matchupId": 7, "type": "moneyline", "prices": [{"price": 120}]}],
        raw_markets=[
            {
                "id": 7,
                "type": "matchup",
                "participants": [
                    {"name": "Away Team", "alignment": "away"},
                    {"name": "Home Team", "alignment": "home"},
                ],
            }
        ],
    )
    assert game["league"] == "MLB"
    assert game["label"] == "Away Team vs Home Team"
