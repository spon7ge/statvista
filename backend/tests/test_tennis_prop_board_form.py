from pathlib import Path

from app.domains.tennis.prop_board_form import h2h_rate, hit_rates, load_hit_context


def _write(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


_HEADER = (
    "tourney_date,match_num,winner_name,loser_name,score,"
    "w_ace,l_ace,w_df,l_df,w_bpSaved,w_bpFaced,l_bpSaved,l_bpFaced\n"
)


def test_hit_rates_use_the_newest_current_season_matches(tmp_path: Path):
    _write(
        tmp_path,
        "2026.csv",
        _HEADER
        + "20260101,1,Iga Swiatek,Ann Li,6-0 6-0,1,0,0,0,0,0,0,1\n"
        + "20260201,1,Iga Swiatek,Ann Li,6-0 6-0,2,0,0,0,0,0,0,1\n"
        + "20260301,1,Iga Swiatek,Ann Li,6-0 6-0,8,0,0,0,0,0,0,1\n"
        + "20260401,1,Iga Swiatek,Ann Li,6-0 6-0,9,0,0,0,0,0,0,1\n"
        + "20260501,1,Iga Swiatek,Ann Li,6-0 6-0,10,0,0,0,0,0,0,1\n",
    )
    _write(
        tmp_path,
        "2025.csv",
        _HEADER + "20251201,1,Iga Swiatek,Ann Li,6-0 6-0,0,0,0,0,0,0,0,1\n",
    )
    context = load_hit_context(season=2026, directory=tmp_path)
    games = context.current["iga swiatek"]

    l5, l10, l15 = hit_rates("aces", "over", 5.5, games)

    assert (l5, l10, l15) == (60, 60, 60)
    assert h2h_rate("aces", "over", 5.5, context.h2h["iga swiatek"], "Ann Li") == 50


def test_a_push_is_not_a_hit_and_missing_stats_are_skipped(tmp_path: Path):
    _write(
        tmp_path,
        "2026.csv",
        _HEADER
        + "20260101,1,Iga Swiatek,Ann Li,6-0 6-0,6,0,0,0,0,0,0,0\n"
        + "20260201,1,Iga Swiatek,Ann Li,6-0 6-0,,0,0,0,0,0,0,0\n"
        + "20260301,1,Iga Swiatek,Ann Li,6-0 6-0,7,0,0,0,0,0,0,0\n",
    )
    context = load_hit_context(season=2026, directory=tmp_path)
    games = context.current["iga swiatek"]

    assert hit_rates("aces", "over", 6.5, games)[0] == 50
    assert hit_rates("aces", "over", 6, games)[0] == 50
    assert hit_rates("aces", "under", 6, games)[0] == 0
    assert h2h_rate("aces", "over", 5.5, games, None) is None


def test_missing_directory_is_unavailable(tmp_path: Path):
    context = load_hit_context(season=2026, directory=tmp_path / "absent")
    assert context.unavailable is True
    assert context.current == {}
