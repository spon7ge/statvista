import json
from pathlib import Path

from app.domains.nfl.game_detail import projected_starters_from_depth_charts

FIXTURES = Path(__file__).parent / "fixtures"


def _depth() -> dict:
    return json.loads((FIXTURES / "espn_nfl_depth_charts_preview.json").read_text())


def test_projected_starters_fill_jersey_from_roster_when_depth_chart_omits_it() -> None:
    depth = _depth()
    starters = projected_starters_from_depth_charts(
        depth["34"],
        depth["21"],
        away_jerseys={"4432577": "7"},
        home_jerseys={"4360698": "2"},
    )

    assert starters is not None
    assert starters.away[0].name == "C.J. Stroud"
    assert starters.away[0].jersey == "7"
    assert starters.home[0].name == "Joe Milton III"
    assert starters.home[0].jersey == "2"


def test_projected_starters_keep_jersey_zero_from_roster() -> None:
    depth = _depth()
    starters = projected_starters_from_depth_charts(
        depth["34"],
        depth["21"],
        away_jerseys={"4432577": "0"},
        home_jerseys={"4360698": "16"},
    )

    assert starters is not None
    assert starters.away[0].jersey == "0"
