from __future__ import annotations

from app.domains.betting.player_match_keys import (
    PLAYER_NAME_ALIASES,
    lookup_keys,
    match_player_key,
    strong_norm_player_name,
)


def test_strong_norm_strips_accents():
    assert strong_norm_player_name("Janelle Salaün") == "janelle salaun"
    assert strong_norm_player_name("Laura Juškaitė") == "laura juskaite"
    assert strong_norm_player_name("Leïla Lacan") == "leila lacan"
    assert strong_norm_player_name("Janelle Salaun") == "janelle salaun"


def test_strong_norm_preserves_apostrophe():
    assert strong_norm_player_name("A'ja Wilson") == "a'ja wilson"


def test_strong_norm_collapses_whitespace():
    assert strong_norm_player_name("  Caitlin   Clark  ") == "caitlin clark"


def test_strong_norm_empty():
    assert strong_norm_player_name("") == ""
    assert strong_norm_player_name("   ") == ""


def test_match_player_key_alias_middle_name():
    assert match_player_key("Jessica Lynn Shepard") == "jessica shepard"
    assert match_player_key("Jessica Shepard") == "jessica shepard"


def test_match_player_key_alias_bobby_witt_jr():
    assert match_player_key("Bobby Witt Jr.") == "bobby witt"
    assert match_player_key("Bobby Witt") == "bobby witt"


def test_lookup_keys_fall_back_to_the_name_without_a_generation_suffix():
    assert lookup_keys("Aaron Jones Sr.")[1] == match_player_key("Aaron Jones")
    assert lookup_keys("Michael Pittman Jr.")[1] == "michael pittman"
    assert lookup_keys("James Cook III")[1] == "james cook"
    assert lookup_keys("KC Concepcion Jr.")[1] == "kc concepcion"
    assert "kyle pitts" in lookup_keys("Kyle Pitts Sr.")
    assert "travis etienne" in lookup_keys("Travis Etienne Jr.")
    assert "anthony richardson" in lookup_keys("Anthony Richardson Sr.")


def test_lookup_keys_keep_a_suffixed_player_distinct():
    assert match_player_key("Michael Carter II") != match_player_key("Michael Carter")
    assert lookup_keys("Michael Carter II")[0] == "michael carter ii"


def test_lookup_keys_try_the_full_and_short_given_name():
    assert "matthew hibner" in lookup_keys("Matt Hibner")
    assert "matt hibner" in lookup_keys("Matthew Hibner")


def test_lookup_keys_do_not_strip_a_suffix_in_the_middle():
    assert lookup_keys("Junior Seau") == ("junior seau",)


def test_match_player_key_without_alias_is_strong_norm():
    assert match_player_key("Janelle Salaün") == "janelle salaun"


def test_aliases_are_strong_normed_and_unique():
    assert len(PLAYER_NAME_ALIASES) == len(set(PLAYER_NAME_ALIASES))
    for src, dst in PLAYER_NAME_ALIASES.items():
        assert src == strong_norm_player_name(src)
        assert dst == strong_norm_player_name(dst)
        assert src != dst


def test_combo_name_is_not_aliased_to_solo():
    key = match_player_key("Gabby Williams + Kayla McBride")
    assert "+" in key or " + " in key
    assert key != match_player_key("Gabby Williams")
