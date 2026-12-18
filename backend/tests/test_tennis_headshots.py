import pytest

from app.providers.espn.tennis_headshots import (
    clear_tennis_headshot_cache,
    headshot_href,
    headshots_by_player,
    tennis_athlete_id,
)

SINNER = "https://a.espncdn.com/i/headshots/tennis/players/full/3623.png"


def test_tennis_athlete_id_requires_an_exact_tennis_name():
    payload = {
        "items": [
            {"id": "99", "displayName": "Jannik Sinner", "sport": "basketball", "type": "player"},
            {"id": "3623", "displayName": "Jannik Sinner", "sport": "tennis", "type": "player"},
            {"id": "1", "displayName": "Jannik Other", "sport": "tennis", "type": "player"},
        ]
    }

    assert tennis_athlete_id("Jannik Sinner", payload) == "3623"
    assert tennis_athlete_id("J. Sinner", payload) is None


def test_headshot_href_keeps_only_the_tennis_cdn_portrait():
    assert headshot_href({"headshot": {"href": SINNER}}) == SINNER
    assert headshot_href({"headshot": None}) is None
    assert (
        headshot_href(
            {"headshot": {"href": "https://a.espncdn.com/i/headshots/nba/players/full/1.png"}}
        )
        is None
    )
    assert (
        headshot_href(
            {"headshot": {"href": "http://a.espncdn.com/i/headshots/tennis/players/full/1.png"}}
        )
        is None
    )


@pytest.mark.asyncio
async def test_lookup_reads_the_athlete_portrait():
    clear_tennis_headshot_cache()
    seen: list[str] = []

    async def fetch(url: str):
        seen.append(url)
        if "search" in url:
            return {
                "items": [
                    {
                        "id": "3623",
                        "displayName": "Jannik Sinner",
                        "sport": "tennis",
                        "type": "player",
                    }
                ]
            }
        if url.endswith("/3623"):
            return {"headshot": {"href": SINNER}}
        return {"items": []}

    found = await headshots_by_player(["Jannik Sinner"], fetch_json=fetch)

    assert found == {"jannik sinner": SINNER}
    assert len(seen) == 2
    assert seen[0].startswith("https://site.web.api.espn.com/apis/common/v3/search?")
    assert seen[1] == "https://sports.core.api.espn.com/v2/sports/tennis/athletes/3623"
