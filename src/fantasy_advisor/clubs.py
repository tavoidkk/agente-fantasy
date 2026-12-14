"""Normalize LALIGA club names to the slugs FutbolFantasy uses.

Both sources spell clubs differently ("RCD Espanyol" vs "espanyol"), so the
matching layer needs one shared key. Keep the aliases explicit: a wrong slug
would let the matcher attach another player's price.
"""

from __future__ import annotations

from .matching import normalize

_ALIASES = {
    "rayo": "rayo-vallecano", "rayo vallecano": "rayo-vallecano",
    "atletico de madrid": "atletico", "atletico": "atletico",
    "real betis": "betis", "real club deportivo espanyol": "espanyol",
    "rcd espanyol": "espanyol", "espanyol de barcelona": "espanyol",
    "malaga cf": "malaga", "malaga club de futbol": "malaga",
    "fc barcelona": "barcelona", "getafe cf": "getafe",
    "villarreal cf": "villarreal", "elche cf": "elche",
    "c a osasuna": "osasuna", "ca osasuna": "osasuna",
    "r racing club": "racing", "racing club": "racing",
    "valencia cf": "valencia", "levante ud": "levante",
    "sevilla fc": "sevilla", "rc deportivo": "deportivo",
    "deportivo alaves": "alaves", "athletic club": "athletic",
    "real sociedad": "real-sociedad", "real madrid": "real-madrid",
    "rc celta": "celta", "celta de vigo": "celta",
}


def club_slug(name: str | None) -> str:
    """Return the FutbolFantasy club slug for a LALIGA club name."""
    key = normalize(name)
    if not key:
        return ""
    return _ALIASES.get(key, key.replace(" ", "-"))
