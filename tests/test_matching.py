import unittest

from fantasy_advisor.clubs import club_slug
from fantasy_advisor.matching import find_futbolfantasy_match, find_match, normalize


def ff(name, club, position="Mediocampista", team_id="1"):
    return {
        "name": name, "normalized_name": normalize(name),
        "club_slug": club, "team_id": team_id, "position": position,
        "current_value": 1_000_000,
    }


class ClubSlugTests(unittest.TestCase):
    def test_laliga_names_map_to_futbolfantasy_slugs(self):
        self.assertEqual(club_slug("Athletic Club"), "athletic")
        self.assertEqual(club_slug("Deportivo Alavés"), "alaves")
        self.assertEqual(club_slug("RCD Espanyol"), "espanyol")
        self.assertEqual(club_slug("C.A. Osasuna"), "osasuna")
        self.assertEqual(club_slug("Rayo Vallecano"), "rayo-vallecano")
        self.assertEqual(club_slug("Real Sociedad"), "real-sociedad")
        self.assertEqual(club_slug(""), "")


class TeamAwareMatchingTests(unittest.TestCase):
    def test_short_first_name_matches_a_full_name_in_the_same_club(self):
        players = [ff("Yeray Álvarez", "athletic", "Defensa"),
                   ff("Yeray Bernal", "betis", "Defensa")]
        result = find_futbolfantasy_match("Yeray", players,
                                          club=club_slug("Athletic Club"),
                                          position="Defensa")
        self.assertEqual(result["name"], "Yeray Álvarez")

    def test_duplicate_full_names_are_disambiguated_by_club(self):
        players = [ff("Álvaro García", "rayo-vallecano", "Mediocampista", "14"),
                   ff("Álvaro García", "villarreal", "Delantero", "22")]
        result = find_futbolfantasy_match("Álvaro García", players,
                                          club=club_slug("Rayo Vallecano"),
                                          position="Medio")
        self.assertEqual(result["team_id"], "14")

    def test_exact_name_with_a_different_known_club_is_rejected(self):
        players = [ff("José Alberto López", "racing")]
        self.assertIsNone(find_futbolfantasy_match(
            "José Alberto", players, club=club_slug("Real Betis"), position="Medio"))

    def test_unknown_ff_club_does_not_create_a_false_rejection(self):
        players = [ff("José Alberto López", "")]
        self.assertEqual(find_futbolfantasy_match(
            "José Alberto", players, club=club_slug("Real Betis"), position="Medio")["name"],
            "José Alberto López")

    def test_ambiguous_same_club_same_position_stays_unmatched(self):
        players = [ff("José Alberto López", "betis", "Mediocampista", "1"),
                   ff("José Alberto López", "betis", "Mediocampista", "2")]
        self.assertIsNone(find_futbolfantasy_match(
            "José Alberto", players, club=club_slug("Real Betis"), position="Medio"))

    def test_position_breaks_a_same_club_tie(self):
        players = [ff("Simeone", "atletico", "Delantero", "1"),
                   ff("Diego Simeone", "atletico", "Entrenador", "2")]
        result = find_futbolfantasy_match("Simeone", players,
                                          club=club_slug("Atlético de Madrid"),
                                          position="Entrenador")
        self.assertEqual(result["name"], "Diego Simeone")

    def test_unique_team_coach_matches_a_shortened_surname(self):
        players = [ff("Quique Sánchez", "alaves", "Entrenador"),
                   ff("Rafa Romero", "alaves", "Portero")]
        result = find_futbolfantasy_match("Sánchez Flores", players,
                                          club=club_slug("Deportivo Alavés"),
                                          position="Entrenador")
        self.assertEqual(result["name"], "Quique Sánchez")

    def test_initials_and_prefixes_match_within_the_club(self):
        players = [ff("Frenkie De Jong", "barcelona"),
                   ff("Rafael Romero", "sevilla", "Portero")]
        self.assertEqual(find_futbolfantasy_match(
            "F. De Jong", players, club=club_slug("FC Barcelona"), position="Medio")["name"],
            "Frenkie De Jong")
        self.assertEqual(find_futbolfantasy_match(
            "Rafa Romero", players, club=club_slug("Sevilla FC"), position="Portero")["name"],
            "Rafael Romero")

    def test_distinctive_first_token_matches_a_different_surname(self):
        players = [ff("Jonny Castro", "alaves", "Defensa")]
        self.assertEqual(find_futbolfantasy_match(
            "Jonny Otto", players, club=club_slug("Deportivo Alavés"),
            position="Defensa")["name"], "Jonny Castro")

    def test_player_absent_from_ff_stays_unmatched(self):
        players = [ff("Miguel Loureiro", "deportivo", "Defensa"),
                   ff("José María Giménez", "deportivo", "Defensa")]
        self.assertIsNone(find_futbolfantasy_match(
            "A. Ferllo", players, club=club_slug("RC Deportivo"), position="Portero"))

    def test_lineup_matching_uses_club_when_available(self):
        lineups = [ff("Yeray Álvarez", "athletic", "Defensa"),
                   ff("Yeray Bernal", "betis", "Defensa")]
        self.assertEqual(find_match("Yeray", lineups, club="athletic",
                                    position="Defensa")["name"], "Yeray Álvarez")
        self.assertEqual(find_match("Giménez", [ff("José María Giménez", "atletico")])["name"],
                         "José María Giménez")


if __name__ == "__main__":
    unittest.main()
