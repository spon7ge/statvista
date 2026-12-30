"""MLB player URL slugs.

A slug is built from a name, never the other way around. Hyphens stay in
names, so turning a slug back into a name would split those players.
"""

from __future__ import annotations

import re
import unicodedata

from app.providers.mlb_stats.people import pick_best_person

_APOSTROPHES = str.maketrans("", "", "'’.")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def player_slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.casefold().translate(_APOSTROPHES)
    text = _NON_ALNUM.sub("-", text).strip("-")
    return text


def slug_is_valid(slug: str) -> bool:
    return bool(_SLUG.fullmatch(str(slug or "").strip().casefold()))


def search_query_from_slug(slug: str) -> str:
    return str(slug or "").strip().replace("-", " ")


def match_person_for_slug(people: list[dict], slug: str) -> dict | None:
    """Prefer pick_best_person so an unsuffixed slug still finds the active Jr."""
    wanted = player_slug(slug)
    if not wanted or not people:
        return None
    query = search_query_from_slug(slug)
    best = pick_best_person(people, query)
    if best is not None:
        best_slug = player_slug(str(best.get("fullName") or ""))
        if best_slug == wanted or best_slug == f"{wanted}-jr":
            return best
    exact = [
        person
        for person in people
        if player_slug(str(person.get("fullName") or "")) == wanted
    ]
    if exact:
        return pick_best_person(exact, query)
    return None
