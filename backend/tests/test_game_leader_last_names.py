from app.domains.nba.game_leaders import last_name_from_full as nba_last_name
from app.domains.nfl.game_detail import last_name_from_full as nfl_last_name
from app.domains.wnba.game_leaders import last_name_from_full as wnba_last_name


def test_nba_last_name_strips_generation_suffix():
    assert nba_last_name("Jabari Smith Jr.") == "Smith"
    assert nba_last_name("Gary Payton II") == "Payton"
    assert nba_last_name("Shai Gilgeous-Alexander") == "Gilgeous-Alexander"


def test_wnba_last_name_strips_generation_suffix():
    assert wnba_last_name("Aerial Powers Jr.") == "Powers"
    assert wnba_last_name("A'ja Wilson") == "Wilson"


def test_nfl_last_name_strips_generation_suffix():
    assert nfl_last_name("Will Anderson Jr.") == "Anderson"
    assert nfl_last_name("Kenneth Walker III") == "Walker"
