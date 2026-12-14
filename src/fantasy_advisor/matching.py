"""Conservative cross-source player-name matching."""

import re
import unicodedata


# LALIGA Fantasy often shortens the display name; FutbolFantasy uses the full
# player name. Keep these explicit aliases narrow so ambiguous surnames do not
# turn into accidental matches.
_PLAYER_NAME_ALIASES = {
    "gimenez": "jose maria gimenez",
    "jose maria gimenez de vargas": "jose maria gimenez",
    "de las sias": "marco de la sias",
    "de la sias": "marco de la sias",
    "marco de las sias": "marco de la sias",
    "marco de la sias": "marco de la sias",
}

# LALIGA and FutbolFantasy name the same position differently ("Medio" vs
# "Mediocampista"). Normalize both before using position as a tie-breaker.
_POSITION_KEYS = {
    "portero": "portero", "por": "portero",
    "defensa": "defensa", "def": "defensa",
    "medio": "mediocampista", "mediocampista": "mediocampista", "med": "mediocampista",
    "delantero": "delantero", "del": "delantero",
    "entrenador": "entrenador", "ent": "entrenador",
}


def normalize(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def canonical_player_name(value: str | None) -> str:
    key = normalize(value)
    return _PLAYER_NAME_ALIASES.get(key, key)


def _tokens(player: dict) -> list[str]:
    return canonical_player_name(player.get("normalized_name") or player.get("name")).split()


def _player_club(player: dict) -> str:
    return normalize(player.get("club_slug"))


def _position_key(value: str | None) -> str:
    return _POSITION_KEYS.get(normalize(value), "")


def _aligned(left: str, right: str) -> bool:
    """Compare one name token against another.

    Accepts an exact token, an initial ("f" -> "frenkie") and a prefix of at
    least three letters ("rafa" -> "rafael", "fer" -> "fernando"). Prefixes
    shorter than three letters stay rejected so "de" cannot match "delgado".
    """
    if not left or not right:
        return False
    if left == right:
        return True
    if len(left) == 1:
        return right.startswith(left)
    return len(left) >= 3 and right.startswith(left)


def _token_window(tokens: list[str], other: list[str]) -> bool:
    """True when ``tokens`` appears contiguously anywhere inside ``other``."""
    size, total = len(tokens), len(other)
    if not size or not total or size > total:
        return False
    return any(all(_aligned(left, right) for left, right in zip(tokens, other[start:start + size]))
               for start in range(total - size + 1))


def _scope(candidates: list[dict], club: str | None) -> list[dict] | None:
    """Filter by club, tolerating FF records whose club is unknown.

    Returns ``None`` when every candidate belongs to a different club: that is
    a rejection, not an ambiguity, so another player's price is never attached.
    """
    if not candidates:
        return None
    if not club:
        return candidates
    wanted = normalize(club)
    same = [player for player in candidates if _player_club(player) == wanted]
    if same:
        return same
    unknown = [player for player in candidates if not _player_club(player)]
    return unknown or None


def _pick(candidates: list[dict], club: str | None,
          position: str | None) -> dict | None:
    """Choose one candidate or ``None`` when the result would be a guess."""
    scoped = _scope(candidates, club)
    if not scoped:
        return None
    wanted = _position_key(position)
    if wanted:
        by_position = [player for player in scoped
                       if _position_key(player.get("position")) == wanted]
        if len(by_position) == 1:
            return by_position[0]
        if len(by_position) > 1:
            return None
        # No position matches. Only accept a lone candidate when FF does not
        # publish a position at all; otherwise this is a different player.
        if any(_position_key(player.get("position")) for player in scoped):
            return None
    return scoped[0] if len(scoped) == 1 else None


def _strict_match(name: str, players: list[dict]) -> tuple[dict | None, bool]:
    key = canonical_player_name(name)
    exact = [p for p in players
             if canonical_player_name(p.get("normalized_name") or p.get("name")) == key]
    if len(exact) == 1:
        return exact[0], True
    if exact:
        return None, True
    tokens = key.split()
    if not tokens:
        return None, True
    candidates = []
    for player in players:
        other = canonical_player_name(player.get("normalized_name") or player.get("name")).split()
        if len(tokens) == len(other) and all(
            ((left.endswith(".") and len(left) == 2) or len(left) == 1)
            and right.startswith(left[0])
            or left == right
            for left, right in zip(tokens, other)
        ):
            candidates.append(player)
    if len(candidates) == 1:
        return candidates[0], True
    return None, bool(candidates)


def _find_team_aware(name: str, players: list[dict], club: str | None,
                     position: str | None, allow_distinctive: bool) -> dict | None:
    tokens = canonical_player_name(name).split()
    if not tokens:
        return None
    key = canonical_player_name(name)
    exact = [player for player in players
             if canonical_player_name(player.get("normalized_name") or player.get("name")) == key]
    if exact:
        chosen = _pick(exact, club, position)
        if chosen is not None:
            return chosen
        # An exact name in the wrong club or position is not this player. Keep
        # looking: a longer FF name (e.g. "Diego Simeone" for "Simeone" as a
        # coach) may be the real match, while genuinely ambiguous exact
        # duplicates are still rejected by the checks below.

    pool = [player for player in players if _token_window(tokens, _tokens(player))]
    chosen = _pick(pool, club, position) if pool else None
    if chosen is not None:
        return chosen
    if pool and _scope(pool, club) is not None:
        # There are compatible candidates but more than one remains: guessing
        # would attach the wrong price.
        return None

    # A club has exactly one coach, so an unlisted coach name is safe to match
    # when the club and the coach position are both known.
    wanted_club = normalize(club)
    if _position_key(position) == "entrenador" and wanted_club:
        coaches = [player for player in players
                   if _position_key(player.get("position")) == "entrenador"
                   and _player_club(player) == wanted_club]
        if len(coaches) == 1:
            return coaches[0]

    # Some feeds shorten a compound name to its distinctive first token
    # ("Jonny Otto" -> "Jonny Castro"). Only a single FF player may carry it.
    if allow_distinctive and len(tokens) >= 2 and len(tokens[0]) >= 5:
        distinctive = [player for player in players if tokens[0] in _tokens(player)]
        if len(distinctive) == 1:
            candidate = distinctive[0]
            candidate_club = _player_club(candidate)
            if not wanted_club or not candidate_club or candidate_club == wanted_club:
                return candidate
    return None


def find_match(name: str, players: list[dict], club: str | None = None,
               position: str | None = None) -> dict | None:
    """Match a projected-lineup row.

    Without club/position it keeps the original strict behaviour. Callers that
    know the club get the team-aware matcher, which resolves short display
    names without ever crossing clubs.
    """
    if club is None and position is None:
        match, _ = _strict_match(name, players)
        return match
    return _find_team_aware(name, players, club, position, allow_distinctive=True)


def find_futbolfantasy_match(name: str, players: list[dict], club: str | None = None,
                             position: str | None = None) -> dict | None:
    """Match a FutbolFantasy price record.

    Accepts a shortened LALIGA display name when the club (and, if needed, the
    position) disambiguates it. Ambiguous names remain unmatched so that
    unrelated players never inherit another player's external data.
    """
    return _find_team_aware(name, players, club, position, allow_distinctive=True)
