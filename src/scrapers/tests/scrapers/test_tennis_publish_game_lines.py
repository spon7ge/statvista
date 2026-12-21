from pathlib import Path


def _source(name: str) -> str:
    return (Path(__file__).resolve().parents[2] / "tennis" / name).read_text()


def test_tennis_sportsbooks_publish_game_lines():
    for name, book in (
        ("tennis_draftking.py", "draftkings"),
        ("tennis_fanduel.py", "fanduel"),
        ("tennis_prizepick.py", "prizepicks"),
        ("tennis_underdog.py", "underdog"),
    ):
        source = _source(name)
        assert "publish_team_lines" in source
        assert f'"{book}"' in source or f"'{book}'" in source
        assert '"tennis"' in source or "'tennis'" in source
