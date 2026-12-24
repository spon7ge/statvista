from __future__ import annotations

from unittest.mock import AsyncMock, patch

import polars as pl
import pytest

from app.domains.nba.player_slug import player_slug, resolve_player_key
from app.providers.espn.nfl_roster import (
    league_roster_player_index,
    norm_player_name,
    parse_roster_athletes,
)


def test_nfl_slug_keeps_suffixes_and_apostrophes() -> None:
    assert player_slug("Ja'Marr Chase") == "jamarr-chase"
    assert player_slug("Amon-Ra St. Brown") == "amon-ra-st-brown"
    assert player_slug("Kenneth Walker III") == "kenneth-walker-iii"


def test_ambiguous_variant_is_no_match() -> None:
    # Exact slug wins, so Josh Allen + Josh Allen Jr. still resolves josh-allen
    # to Josh Allen. Two suffix variants of the same bare name are the miss.
    names = ["Josh Allen Jr.", "Josh Allen Sr."]
    assert resolve_player_key("josh-allen", names) is None


def test_exact_slug_wins_over_suffix_variant() -> None:
    names = ["Josh Allen", "Josh Allen Jr."]
    assert resolve_player_key("josh-allen", names) == "josh allen"
    assert resolve_player_key("josh-allen-jr", names) == "josh allen jr."


def test_nba_resolve_player_key_still_matches_identical_names() -> None:
    # NBA pages keep the shared name-key helper. Identical display names are
    # one lookup key there; NFL identity checks live in resolve_nfl_player_key.
    assert resolve_player_key("justin-jefferson", ["Justin Jefferson", "Justin Jefferson"]) == (
        "justin jefferson"
    )


def _grouped_roster_payload() -> dict:
    return {
        "athletes": [
            {
                "position": "offense",
                "items": [
                    {
                        "id": "3918298",
                        "displayName": "Ja'Marr Chase",
                        "position": {"abbreviation": "WR"},
                    },
                ],
            },
            {
                "position": "practiceSquad",
                "items": [
                    {
                        "id": "1",
                        "displayName": "Practice Squad Player",
                        "position": {"abbreviation": "WR"},
                    }
                ],
            },
        ]
    }


def test_league_roster_index_reads_grouped_nfl_athletes() -> None:
    index = league_roster_player_index(
        _grouped_roster_payload(),
        team_abbrev="CIN",
    )
    chase = index[norm_player_name("Ja'Marr Chase")]
    assert chase["espn_id"] == "3918298"
    assert chase["position"] == "WR"
    assert chase["team_abbrev"] == "CIN"
    assert chase["name"] == "Ja'Marr Chase"
    assert chase["headshot_url"] == (
        "https://a.espncdn.com/i/headshots/nfl/players/full/3918298.png"
    )
    assert norm_player_name("Practice Squad Player") not in index


def _roster_payload_with_ir_and_suspended() -> dict:
    payload = _grouped_roster_payload()
    payload["athletes"].extend(
        [
            {
                "position": "injuredReserveOrOut",
                "items": [
                    {
                        "id": "4035538",
                        "displayName": "Tee Higgins",
                        "position": {"abbreviation": "WR"},
                    }
                ],
            },
            {
                "position": "suspended",
                "items": [
                    {
                        "id": "4241985",
                        "displayName": "Suspended Player",
                        "position": {"abbreviation": "WR"},
                    }
                ],
            },
        ]
    )
    return payload


def test_league_roster_index_includes_injured_reserve_athlete() -> None:
    payload = _roster_payload_with_ir_and_suspended()
    index = league_roster_player_index(payload, team_abbrev="CIN")
    higgins = index[norm_player_name("Tee Higgins")]
    assert higgins["espn_id"] == "4035538"
    assert higgins["name"] == "Tee Higgins"
    assert higgins["team_abbrev"] == "CIN"
    assert higgins["position"] == "WR"
    suspended = index[norm_player_name("Suspended Player")]
    assert suspended["espn_id"] == "4241985"
    preview_names = {athlete.name for athlete in parse_roster_athletes(payload)}
    assert "Ja'Marr Chase" in preview_names
    assert "Tee Higgins" not in preview_names
    assert "Suspended Player" not in preview_names
    assert "Practice Squad Player" not in preview_names
    assert norm_player_name("Practice Squad Player") not in index


def test_league_roster_index_drops_colliding_identical_names() -> None:
    payload = {
        "athletes": [
            {
                "position": "offense",
                "items": [
                    {
                        "id": "4262921",
                        "displayName": "Justin Jefferson",
                        "position": {"abbreviation": "WR"},
                    },
                    {
                        "id": "4429205",
                        "displayName": "Justin Jefferson",
                        "position": {"abbreviation": "LB"},
                    },
                    {
                        "id": "3918298",
                        "displayName": "Ja'Marr Chase",
                        "position": {"abbreviation": "WR"},
                    },
                ],
            }
        ]
    }
    index = league_roster_player_index(payload, team_abbrev="MIN")
    assert norm_player_name("Justin Jefferson") not in index
    chase = index[norm_player_name("Ja'Marr Chase")]
    assert chase["espn_id"] == "3918298"


def _teams_payload() -> dict:
    return {
        "sports": [
            {
                "leagues": [
                    {
                        "teams": [
                            {"team": {"id": "4", "abbreviation": "CIN"}},
                            {"team": {"id": "8", "abbreviation": "DET"}},
                        ]
                    }
                ]
            }
        ]
    }


@pytest.mark.asyncio
async def test_get_nfl_player_index_merges_teams_and_caches() -> None:
    from app.providers.espn import nfl_roster as roster_svc

    roster_svc.clear_nfl_player_index_cache()
    calls: list[str] = []

    async def fake_get_json(key, url, **kwargs):
        calls.append(url)
        if url.endswith("/teams"):
            return _teams_payload()
        if "/teams/4/roster" in url:
            return _grouped_roster_payload()
        if "/teams/8/roster" in url:
            return {
                "athletes": [
                    {
                        "position": "offense",
                        "items": [
                            {
                                "id": "4374302",
                                "displayName": "Amon-Ra St. Brown",
                                "position": {"abbreviation": "WR"},
                            }
                        ],
                    }
                ]
            }
        return {}

    with patch.object(roster_svc, "get_json", side_effect=fake_get_json):
        first = await roster_svc.get_nfl_player_index()
        second = await roster_svc.get_nfl_player_index()

    chase = first[norm_player_name("Ja'Marr Chase")]
    assert chase["team_abbrev"] == "CIN"
    brown = first[norm_player_name("Amon-Ra St. Brown")]
    assert brown["espn_id"] == "4374302"
    assert brown["team_abbrev"] == "DET"
    assert second is first
    assert calls.count("https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/teams") == 1


@pytest.mark.asyncio
async def test_get_nfl_player_index_drops_cross_team_identical_names() -> None:
    from app.providers.espn import nfl_roster as roster_svc

    roster_svc.clear_nfl_player_index_cache()

    async def fake_get_json(key, url, **kwargs):
        if url.endswith("/teams"):
            return {
                "sports": [
                    {
                        "leagues": [
                            {
                                "teams": [
                                    {"team": {"id": "16", "abbreviation": "MIN"}},
                                    {"team": {"id": "5", "abbreviation": "CLE"}},
                                    {"team": {"id": "34", "abbreviation": "HOU"}},
                                ]
                            }
                        ]
                    }
                ]
            }
        if "/teams/16/roster" in url:
            return {
                "athletes": [
                    {
                        "position": "offense",
                        "items": [
                            {
                                "id": "4262921",
                                "displayName": "Justin Jefferson",
                                "position": {"abbreviation": "WR"},
                            }
                        ],
                    }
                ]
            }
        if "/teams/5/roster" in url:
            return {
                "athletes": [
                    {
                        "position": "defense",
                        "items": [
                            {
                                "id": "4429205",
                                "displayName": "Justin Jefferson",
                                "position": {"abbreviation": "LB"},
                            }
                        ],
                    }
                ]
            }
        if "/teams/34/roster" in url:
            return {
                "athletes": [
                    {
                        "position": "offense",
                        "items": [
                            {
                                "id": "4432577",
                                "displayName": "C.J. Stroud",
                                "position": {"abbreviation": "QB"},
                            }
                        ],
                    }
                ]
            }
        return {}

    with patch.object(roster_svc, "get_json", side_effect=fake_get_json):
        index = await roster_svc.get_nfl_player_index()

    assert norm_player_name("Justin Jefferson") not in index
    stroud = index[norm_player_name("C.J. Stroud")]
    assert stroud["espn_id"] == "4432577"
    assert stroud["team_abbrev"] == "HOU"


@pytest.mark.asyncio
async def test_resolve_nfl_player_key_uses_cache_and_espn_names() -> None:
    from app.domains.nfl.player_slug import resolve_nfl_player_key

    frame = pl.DataFrame({"player_display_name": ["Kenneth Walker III"]})
    index = {
        "ja'marr chase": {
            "espn_id": "3918298",
            "position": "WR",
            "team_abbrev": "CIN",
            "headshot_url": "https://a.espncdn.com/i/headshots/nfl/players/full/3918298.png",
            "name": "Ja'Marr Chase",
        }
    }

    with (
        patch(
            "app.domains.nfl.player_slug.load_nfl_table",
            return_value=frame,
        ),
        patch(
            "app.domains.nfl.player_slug.get_nfl_player_index",
            new=AsyncMock(return_value=index),
        ),
    ):
        key, roster, espn_ok = await resolve_nfl_player_key("jamarr-chase")
        walker, _, _ = await resolve_nfl_player_key("kenneth-walker-iii")

    assert key == "ja'marr chase"
    assert walker == "kenneth walker iii"
    assert roster is index
    assert espn_ok is True


@pytest.mark.asyncio
async def test_resolve_nfl_player_key_missing_cache_still_uses_espn() -> None:
    from app.domains.nfl.player_slug import resolve_nfl_player_key

    index = {
        "ja'marr chase": {
            "espn_id": "3918298",
            "position": "WR",
            "team_abbrev": "CIN",
            "headshot_url": "https://a.espncdn.com/i/headshots/nfl/players/full/3918298.png",
            "name": "Ja'Marr Chase",
        }
    }

    with (
        patch(
            "app.domains.nfl.player_slug.load_nfl_table",
            side_effect=FileNotFoundError("missing cache"),
        ),
        patch(
            "app.domains.nfl.player_slug.get_nfl_player_index",
            new=AsyncMock(return_value=index),
        ),
    ):
        key, roster, espn_ok = await resolve_nfl_player_key("jamarr-chase")

    assert key == "ja'marr chase"
    assert roster is index
    assert espn_ok is True


@pytest.mark.asyncio
async def test_resolve_nfl_player_key_espn_down_sets_flag() -> None:
    from app.domains.nfl.player_slug import resolve_nfl_player_key

    frame = pl.DataFrame({"player_display_name": ["Ja'Marr Chase"]})

    with (
        patch(
            "app.domains.nfl.player_slug.load_nfl_table",
            return_value=frame,
        ),
        patch(
            "app.domains.nfl.player_slug.get_nfl_player_index",
            new=AsyncMock(side_effect=RuntimeError("espn down")),
        ),
    ):
        key, roster, espn_ok = await resolve_nfl_player_key("jamarr-chase")

    assert key == "ja'marr chase"
    assert roster == {}
    assert espn_ok is False


@pytest.mark.asyncio
async def test_resolve_nfl_player_key_identical_names_with_distinct_ids_miss() -> None:
    from app.domains.nfl.player_slug import resolve_nfl_player_key

    frame = pl.DataFrame(
        {
            "player_display_name": ["Justin Jefferson", "Justin Jefferson", "C.J. Stroud"],
            "player_id": ["00-0036322", "00-0041075", "00-0039163"],
        }
    )
    index = {
        "justin jefferson": {
            "espn_id": "4429205",
            "position": "LB",
            "team_abbrev": "CLE",
            "headshot_url": "https://a.espncdn.com/i/headshots/nfl/players/full/4429205.png",
            "name": "Justin Jefferson",
        },
        "c.j. stroud": {
            "espn_id": "4432577",
            "position": "QB",
            "team_abbrev": "HOU",
            "headshot_url": "https://a.espncdn.com/i/headshots/nfl/players/full/4432577.png",
            "name": "C.J. Stroud",
        },
    }

    with (
        patch(
            "app.domains.nfl.player_slug.load_nfl_table",
            return_value=frame,
        ),
        patch(
            "app.domains.nfl.player_slug.get_nfl_player_index",
            new=AsyncMock(return_value=index),
        ),
    ):
        collided, _, _ = await resolve_nfl_player_key("justin-jefferson")
        stroud, _, _ = await resolve_nfl_player_key("cj-stroud")

    assert collided is None
    assert stroud == "c.j. stroud"
