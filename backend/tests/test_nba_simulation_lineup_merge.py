"""RotoWire outs beat ESPN when RotoWire lists the player."""

from app.domains.nba.simulation.assemble import apply_rotowire_lineup


def _row(key, name, injury=None, starter=False):
    return {
        "key": key,
        "name": name,
        "starter": starter,
        "gtd": False,
        "injury_status": injury,
    }


def test_ofs_out_from_rotowire_marks_the_player_out() -> None:
    rows = [_row("goga bitadze", "Goga Bitadze")]
    packed, matched = apply_rotowire_lineup(
        rows,
        {"starters": [], "out": ["Goga Bitadze"], "questionable": []},
        event_id="1",
    )
    assert packed[0]["injury_status"] == "Out"
    assert matched["out"] == ["goga bitadze"]


def test_espn_out_is_kept_only_when_rotowire_does_not_list_the_player() -> None:
    rows = [
        _row("listed player", "Listed Player", injury="Out"),
        _row("espn only", "ESPN Only", injury="Out"),
    ]
    packed, _matched = apply_rotowire_lineup(
        rows,
        {
            "starters": [{"name": "Listed Player", "gtd": False}],
            "out": [],
            "questionable": [],
        },
        event_id="1",
    )
    by_key = {row["key"]: row for row in packed}
    assert by_key["listed player"]["injury_status"] is None
    assert by_key["listed player"]["starter"] is True
    assert by_key["espn only"]["injury_status"] == "Out"
