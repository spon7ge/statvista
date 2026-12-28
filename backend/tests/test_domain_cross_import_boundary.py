"""Domain modules may not import each other.

The tree already did, in the prop-board and season-log paths, when this check
was still ``assert violations == []`` and failing. The allowlist freezes that
set. A new import fails the test. Removing an old one does not: shrink the
allowlist in the same change that deletes the import.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

_DOMAIN_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+app\.domains\.(\w+)", re.MULTILINE)

# Count, not just the pair. Two ``betting`` imports in one file are two
# violations, so a third one is new.
_ALLOWED: Counter[str] = Counter(
    {
        "betting/season_log_cache.py imports app.domains.nba": 1,
        "betting/season_log_cache.py imports app.domains.wnba": 1,
        "mlb/prop_board.py imports app.domains.betting": 2,
        "mlb/props.py imports app.domains.betting": 1,
        "nba/game_detail.py imports app.domains.betting": 4,
        "nba/player_splits.py imports app.domains.betting": 1,
        "nba/game_players.py imports app.domains.betting": 6,
        "nba/hot_streaks.py imports app.domains.betting": 1,
        "nba/player_logs.py imports app.domains.betting": 2,
        "nba/player_profile.py imports app.domains.betting": 3,
        "nba/player_slug.py imports app.domains.betting": 2,
        "nba/game_leaders.py imports app.domains.betting": 1,
        "nba/prop_board.py imports app.domains.betting": 7,
        "nba/prop_board_cluster.py imports app.domains.wnba": 1,
        "nba/prop_board_mains.py imports app.domains.betting": 2,
        "nba/team_preview.py imports app.domains.betting": 1,
        "nfl/game_detail.py imports app.domains.betting": 2,
        "nfl/hot_streaks.py imports app.domains.betting": 1,
        "nfl/prop_board.py imports app.domains.betting": 3,
        "nfl/prop_board_form.py imports app.domains.betting": 2,
        "nfl/prop_board.py imports app.domains.nba": 3,
        "nfl/player_slug.py imports app.domains.nba": 1,
        "nfl/player_slug.py imports app.domains.betting": 2,
        "nfl/player_profile.py imports app.domains.betting": 2,
        "nfl/team_preview.py imports app.domains.betting": 1,
        "nfl/odds_lines.py imports app.domains.nba": 1,
        "nfl/routes.py imports app.domains.nba": 2,
        "mlb/odds_lines.py imports app.domains.nba": 1,
        "mlb/routes.py imports app.domains.nba": 1,
        "wnba/game_detail.py imports app.domains.betting": 4,
        "wnba/game_leaders.py imports app.domains.betting": 1,
        "wnba/game_props.py imports app.domains.betting": 1,
        "wnba/prop_board.py imports app.domains.betting": 4,
        "wnba/props.py imports app.domains.betting": 2,
        "wnba/team_preview.py imports app.domains.betting": 1,
    }
)


def cross_domain_imports(domains_dir: Path) -> Counter[str]:
    violations: Counter[str] = Counter()
    for path in domains_dir.rglob("*.py"):
        if not path.is_file():
            continue
        own_domain = path.relative_to(domains_dir).parts[0]
        for match in _DOMAIN_IMPORT_RE.finditer(path.read_text()):
            other_domain = match.group(1)
            if other_domain != own_domain:
                violations[
                    f"{path.relative_to(domains_dir)} imports app.domains.{other_domain}"
                ] += 1
    return violations


def unexpected_imports(found: Counter[str], allowed: Counter[str]) -> Counter[str]:
    """Imports whose count is higher than the allowlist."""
    return found - allowed


def test_no_new_domain_cross_imports() -> None:
    domains_dir = Path(__file__).parents[1] / "app" / "domains"
    extra = unexpected_imports(cross_domain_imports(domains_dir), _ALLOWED)
    assert not extra, dict(extra)


def test_checker_flags_an_injected_violation(tmp_path: Path) -> None:
    nba = tmp_path / "nba"
    nba.mkdir()
    (nba / "fresh.py").write_text("from app.domains.mlb import standings\n")
    found = cross_domain_imports(tmp_path)
    assert found["nba/fresh.py imports app.domains.mlb"] == 1
    assert unexpected_imports(found, _ALLOWED)
