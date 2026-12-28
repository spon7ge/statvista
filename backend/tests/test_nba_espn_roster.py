from app.providers.espn.nba_roster import enrich_starters, norm_player_name


def test_enrich_starters_matches_roster_name_with_generation_suffix():
    index = {
        norm_player_name("Michael Porter Jr."): {"jersey": "5", "position": "F"},
        norm_player_name("Zion Williamson"): {"jersey": "1", "position": "F"},
    }
    enriched = enrich_starters(
        [{"name": "Michael Porter", "position": "SF"}],
        index,
    )
    assert enriched[0].name == "Michael Porter"
    assert enriched[0].jersey == "5"


def test_enrich_starters_keeps_exact_name_when_suffix_variant_exists():
    index = {
        norm_player_name("Michael Carter"): {"jersey": "20", "position": "G"},
        norm_player_name("Michael Carter II"): {"jersey": "7", "position": "G"},
    }
    enriched = enrich_starters(
        [{"name": "Michael Carter", "position": "PG"}],
        index,
    )
    assert enriched[0].jersey == "20"


def test_enrich_starters_skips_ambiguous_suffix_match():
    index = {
        norm_player_name("Gary Trent Jr."): {"jersey": "33", "position": "G"},
        norm_player_name("Gary Trent Sr."): {"jersey": "11", "position": "G"},
    }
    enriched = enrich_starters(
        [{"name": "Gary Trent", "position": "SG"}],
        index,
    )
    assert enriched[0].jersey is None


def test_enrich_starters_keeps_jersey_zero():
    index = {
        norm_player_name("Jayson Tatum"): {"jersey": "0", "position": "F"},
    }
    enriched = enrich_starters(
        [{"name": "Jayson Tatum", "position": "SF"}],
        index,
    )
    assert enriched[0].jersey == "0"
