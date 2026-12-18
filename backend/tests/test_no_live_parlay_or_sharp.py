"""ParlayAPI and SharpAPI are not part of the live odds path."""

from __future__ import annotations

import importlib
import inspect

import pytest

from app.domains.mlb import odds as mlb_odds
from app.domains.wnba import game_props as wnba_game_props
from app.providers.pinnacle import team_odds as wnba_team_odds


def test_config_does_not_read_parlay_or_sharp_keys():
    import app.core.config as config

    assert not hasattr(config, "PARLAY_API_KEY")
    assert not hasattr(config, "SHARP_API_KEY")


@pytest.mark.parametrize(
    "module_name",
    [
        "app.providers.parlay",
        "app.providers.parlay.client",
        "app.providers.sharp",
        "app.providers.sharp.odds",
        "app.domains.betting.parlay_odds",
        "app.domains.betting.parlay_props",
    ],
)
def test_live_parlay_and_sharp_modules_are_gone(module_name: str):
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(module_name)


def test_matchup_and_game_props_do_not_call_the_removed_apis():
    for module in (mlb_odds, wnba_team_odds, wnba_game_props):
        source = inspect.getsource(module)
        assert "fetch_sharp_odds_rows" not in source
        assert "sharpapi" not in source.lower()
        assert "parlay_get" not in source
        assert "PARLAY_API" not in source
        assert "providers.parlay" not in source
        assert "providers.sharp" not in source
