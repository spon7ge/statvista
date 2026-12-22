"""Games started from ESPN athlete season averages."""

from app.providers.espn.athlete_season_stats import games_started_from_athlete_stats


def _payload(*, year: int, started: str) -> dict:
    return {
        "categories": [
            {
                "name": "averages",
                "labels": ["GP", "GS", "MIN"],
                "names": ["gamesPlayed", "gamesStarted", "avgMinutes"],
                "statistics": [
                    {
                        "season": {"year": year - 1, "displayName": "prior"},
                        "stats": ["10", "4", "20.0"],
                    },
                    {
                        "season": {"year": year, "displayName": "current"},
                        "stats": ["23", started, "36.4"],
                    },
                ],
            }
        ]
    }


def test_games_started_uses_the_latest_season_row():
    assert games_started_from_athlete_stats(_payload(year=2027, started="23")) == 23


def test_games_started_is_missing_when_the_averages_block_is_absent():
    assert games_started_from_athlete_stats({"categories": []}) is None
