import pytest
from app.domains.wnba import game_props as gp
from app.domains.wnba.game_props import pick_best_quote, group_game_prop_categories
from app.domains.wnba.schemas_game_props import WnbaGamePropPlayer
from app.domains.betting.prop_stat_keys import GAME_PROP_CATEGORY_ORDER, display_stat_label
from app.providers.espn.wnba_roster import norm_player_name


def test_pick_best_quote_highest_american():
    q = pick_best_quote([("fanduel", -110), ("draftkings", -105), ("novig", -120)])
    assert q is not None
    assert q.american == -105
    assert q.book == "draftkings"


def test_pick_best_quote_tie_uses_book_priority():
    q = pick_best_quote([("draftkings", 100), ("novig", 100)])
    assert q is not None
    assert q.book == "novig"


def test_pick_best_quote_empty():
    assert pick_best_quote([]) is None


def test_group_game_prop_categories_stable_order():
    players = {
        "assists": [
            WnbaGamePropPlayer(
                player_name="A",
                team_abbrev="MIN",
                headshot_url=None,
                line=5.5,
                over=None,
                under=None,
            )
        ],
        "points": [
            WnbaGamePropPlayer(
                player_name="B",
                team_abbrev="SEA",
                headshot_url=None,
                line=18.5,
                over=None,
                under=None,
            )
        ],
    }
    cats = group_game_prop_categories(players)
    assert [c.stat for c in cats] == ["points", "assists"]
    assert cats[0].label == display_stat_label("points")


def test_game_prop_category_order_includes_core():
    assert "points" in GAME_PROP_CATEGORY_ORDER
    assert "rebounds" in GAME_PROP_CATEGORY_ORDER
    assert "assists" in GAME_PROP_CATEGORY_ORDER
    assert GAME_PROP_CATEGORY_ORDER.index("points") < GAME_PROP_CATEGORY_ORDER.index(
        "rebounds"
    )


def _pp(player: str, line: float) -> dict:
    return {
        "player_name": player,
        "stat_type": "points",
        "line_score": line,
        "odds_type": "standard",
    }


def _book(player: str, side: str, line: float, american: int, *, stat_field: str) -> dict:
    return {
        "player_name": player,
        stat_field: "points",
        "side": side,
        "line_score": line,
        "american_price": american,
    }


def _roster(*entries: tuple[str, str, str | None]) -> dict:
    return {
        norm_player_name(name): {
            "team_abbrev": team,
            "headshot_url": headshot,
            "espn_id": "1",
            "position": None,
        }
        for name, team, headshot in entries
    }


def _stub(monkeypatch, *, pp=None, dk=None, fd=None, novig=None, roster=None):
    monkeypatch.setattr(gp, "fetch_latest_prizepicks", lambda league="wnba": pp or [])
    monkeypatch.setattr(gp, "fetch_latest_underdog", lambda league="wnba": [])
    monkeypatch.setattr(gp, "fetch_latest_prophetx", lambda league="wnba": [])
    monkeypatch.setattr(gp, "fetch_latest_novig", lambda league="wnba": novig or [])
    monkeypatch.setattr(gp, "fetch_latest_pinnacle", lambda league="wnba": [])
    monkeypatch.setattr(gp, "fetch_latest_draftkings", lambda league="wnba": dk or [])
    monkeypatch.setattr(gp, "fetch_latest_fanduel", lambda league="wnba": fd or [])

    async def fake_roster():
        return roster or {}

    monkeypatch.setattr(gp, "build_wnba_player_index", fake_roster)

    class FakeTeam:
        id = "1"
        abbrev = "MIN"

    class FakeHome:
        id = "2"
        abbrev = "SEA"

    class FakeDetail:
        away = FakeTeam()
        home = FakeHome()

    async def fake_detail(_id: str):
        return FakeDetail()

    monkeypatch.setattr(gp, "get_game_detail", fake_detail)


@pytest.mark.asyncio
async def test_get_wnba_props_for_game_uses_snapshots_for_matchup(monkeypatch):
    _stub(
        monkeypatch,
        pp=[
            _pp("N. Collier", 22.5),
            _pp("J. Loyd", 18.5),
            _pp("A. Wilson", 20.5),
        ],
        dk=[
            _book("N. Collier", "over", 22.5, -110, stat_field="market_type"),
            _book("N. Collier", "under", 22.5, -110, stat_field="market_type"),
            _book("J. Loyd", "over", 18.5, -115, stat_field="market_type"),
        ],
        fd=[_book("N. Collier", "over", 22.5, -105, stat_field="market_type")],
        novig=[_book("N. Collier", "under", 22.5, 100, stat_field="stat_name")],
        roster=_roster(
            ("N. Collier", "MIN", None),
            ("J. Loyd", "SEA", None),
            ("A. Wilson", "LVA", None),
        ),
    )

    res = await gp.get_wnba_props_for_game(espn_event_id="401770001", app="prizepicks")
    assert res.away_abbrev == "MIN"
    assert res.home_abbrev == "SEA"
    assert len(res.categories) == 1
    names = {p.player_name for p in res.categories[0].players}
    assert names == {"N. Collier", "J. Loyd"}
    collier = next(p for p in res.categories[0].players if p.player_name == "N. Collier")
    assert collier.line == 22.5
    assert collier.over is not None and collier.over.american == -105
    assert collier.over.book == "fanduel"
    assert collier.under is not None and collier.under.american == 100
    assert collier.under.book == "novig"


@pytest.mark.asyncio
async def test_get_wnba_props_for_game_unsupported_app():
    with pytest.raises(ValueError):
        await gp.get_wnba_props_for_game(espn_event_id="401770001", app="kalshi")


@pytest.mark.asyncio
async def test_opposite_side_quotes_without_dfs_side_row(monkeypatch):
    _stub(
        monkeypatch,
        pp=[_pp("N. Collier", 22.5)],
        dk=[
            _book("N. Collier", "over", 22.5, -110, stat_field="market_type"),
            _book("N. Collier", "under", 22.5, -105, stat_field="market_type"),
        ],
        novig=[_book("N. Collier", "under", 22.5, 100, stat_field="stat_name")],
        roster=_roster(("N. Collier", "MIN", None)),
    )

    res = await gp.get_wnba_props_for_game(espn_event_id="401770001", app="prizepicks")
    assert len(res.categories) == 1
    collier = res.categories[0].players[0]
    assert collier.line == 22.5
    assert collier.over is not None and collier.over.book == "draftkings"
    assert collier.under is not None and collier.under.american == 100
    assert collier.under.book == "novig"


@pytest.mark.asyncio
async def test_one_sided_quote_leaves_other_side_null(monkeypatch):
    _stub(
        monkeypatch,
        pp=[_pp("J. Loyd", 18.5)],
        dk=[_book("J. Loyd", "over", 18.5, -115, stat_field="market_type")],
        roster=_roster(("J. Loyd", "SEA", None)),
    )

    res = await gp.get_wnba_props_for_game(espn_event_id="401770001", app="prizepicks")
    assert len(res.categories) == 1
    loyd = res.categories[0].players[0]
    assert loyd.over is not None
    assert loyd.under is None


@pytest.mark.asyncio
async def test_roster_failure_sets_error_and_drops_unplaced_players(monkeypatch):
    _stub(
        monkeypatch,
        pp=[_pp("J. Loyd", 18.5)],
        dk=[_book("J. Loyd", "over", 18.5, -115, stat_field="market_type")],
    )

    async def boom():
        raise RuntimeError("ESPN roster down")

    monkeypatch.setattr(gp, "build_wnba_player_index", boom)

    res = await gp.get_wnba_props_for_game(espn_event_id="401770001", app="prizepicks")
    assert res.error is not None and "roster_unavailable" in res.error
    assert res.categories == []


@pytest.mark.asyncio
async def test_roster_headshot_attaches_for_matchup_player(monkeypatch):
    _stub(
        monkeypatch,
        pp=[_pp("J. Loyd", 18.5)],
        roster=_roster(("J. Loyd", "SEA", "https://example.com/loyd.png")),
    )

    res = await gp.get_wnba_props_for_game(espn_event_id="401770001", app="prizepicks")
    assert res.error is None
    loyd = res.categories[0].players[0]
    assert loyd.headshot_url == "https://example.com/loyd.png"


@pytest.mark.asyncio
async def test_empty_categories_when_no_dfs_for_matchup(monkeypatch):
    _stub(
        monkeypatch,
        pp=[_pp("A. Wilson", 20.5)],
        dk=[_book("N. Collier", "over", 22.5, -110, stat_field="market_type")],
        roster=_roster(
            ("A. Wilson", "LVA", None),
            ("N. Collier", "MIN", None),
        ),
    )

    res = await gp.get_wnba_props_for_game(espn_event_id="401770001", app="prizepicks")
    assert res.categories == []


def test_route_game_props_404(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)

    async def boom(**_kwargs):
        raise LookupError("missing")

    monkeypatch.setattr(gp, "get_wnba_props_for_game", boom)
    import app.domains.wnba.routes as routes

    monkeypatch.setattr(routes, "get_wnba_props_for_game", boom)
    res = client.get("/api/wnba/props/game/999999?app=prizepicks")
    assert res.status_code == 404
    assert res.json()["detail"] == "Game not found"


def test_route_game_props_422_bad_app():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    res = client.get("/api/wnba/props/game/401770001?app=notabook")
    assert res.status_code == 422
