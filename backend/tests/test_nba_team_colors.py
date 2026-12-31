from app.domains.nba.team_colors import team_color


def test_hornets_use_teal_display_color() -> None:
    assert team_color("CHA") == "#00788C"


def test_suns_keep_purple_so_they_do_not_match_charlotte() -> None:
    assert team_color("PHX") == "#1D1160"
    assert team_color("PHO") == "#1D1160"
