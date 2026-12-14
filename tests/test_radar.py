import unittest

from fantasy_advisor.radar import (GROUP_LABELS, clause_advice, radar_action,
                                   radar_group, radar_sort_key, radar_why)

NOW = "2026-11-19T12:00:00Z"


def player(**overrides):
    result = {
        "name": "Jugador",
        "buyoutClause": 50000000,
        "clauseLockedUntil": None,
        "value": 40000000,
        "dailyChange": 1000000,
        "averagePoints": 5.0,
        "signals": [],
        "shielded": False,
    }
    result.update(overrides)
    return result


class RadarGroupTests(unittest.TestCase):
    def test_no_clause_or_shielded_lands_in_group_d(self):
        self.assertEqual(radar_group(player(buyoutClause=None), NOW), "D")
        self.assertEqual(radar_group(player(buyoutClause=0), NOW), "D")
        self.assertEqual(radar_group(player(shielded=True), NOW), "D")

    def test_no_lock_or_expired_lock_is_available_now(self):
        self.assertEqual(radar_group(player(), NOW), "A")
        self.assertEqual(radar_group(player(clauseLockedUntil="2026-11-19T11:00:00Z"), NOW), "A")

    def test_lock_within_24_h_and_further_away(self):
        self.assertEqual(radar_group(player(clauseLockedUntil="2026-11-19T18:00:00Z"), NOW), "B")
        self.assertEqual(radar_group(player(clauseLockedUntil="2026-11-21T12:00:00Z"), NOW), "C")

    def test_unreadable_date_has_no_invented_group(self):
        self.assertEqual(radar_group(player(clauseLockedUntil="sin fecha"), NOW), "D")

    def test_every_group_has_a_spanish_label(self):
        self.assertEqual(set(GROUP_LABELS), set("ABCD"))
        self.assertTrue(all(GROUP_LABELS.values()))


class RadarOrderTests(unittest.TestCase):
    def test_group_order_is_available_soon_far_then_no_data(self):
        rows = [
            player(name="Sin datos", buyoutClause=None),
            player(name="Lejana", clauseLockedUntil="2026-11-25T12:00:00Z"),
            player(name="Pronto", clauseLockedUntil="2026-11-19T18:00:00Z"),
            player(name="Ahora", dailyChange=0),
        ]
        ordered = sorted(rows, key=lambda row: radar_sort_key(row, NOW))
        self.assertEqual([row["name"] for row in ordered], ["Ahora", "Pronto", "Lejana", "Sin datos"])

    def test_available_sorts_by_largest_rise_then_average(self):
        rows = [
            player(name="Plana", dailyChange=0, averagePoints=9),
            player(name="Sube", dailyChange=2000000, averagePoints=1),
            player(name="Sube mucho", dailyChange=3000000, averagePoints=0),
        ]
        ordered = sorted(rows, key=lambda row: radar_sort_key(row, NOW))
        self.assertEqual([row["name"] for row in ordered], ["Sube mucho", "Sube", "Plana"])

    def test_upcoming_sorts_by_soonest_unlock(self):
        rows = [
            player(name="Tarde", clauseLockedUntil="2026-11-20T10:00:00Z"),
            player(name="Pronto", clauseLockedUntil="2026-11-19T15:00:00Z"),
        ]
        ordered = sorted(rows, key=lambda row: radar_sort_key(row, NOW))
        self.assertEqual([row["name"] for row in ordered], ["Pronto", "Tarde"])

    def test_available_puts_the_cheapest_recovery_first_and_the_worst_last(self):
        rows = [
            player(name="Recupera en 898 días", buyoutClause=900000000,
                   value=40000000, dailyChange=957684),
            player(name="Cláusula bajo valor", buyoutClause=30000000,
                   value=40000000, dailyChange=0),
            player(name="Recupera en 5 días", buyoutClause=45000000,
                   value=40000000, dailyChange=1000000),
        ]
        ordered = sorted(rows, key=lambda row: radar_sort_key(row, NOW))
        self.assertEqual([row["name"] for row in ordered],
                         ["Cláusula bajo valor", "Recupera en 5 días",
                          "Recupera en 898 días"])

    def test_player_without_rising_price_ranks_after_a_recoverable_overprice(self):
        rows = [
            player(name="Sin subida", buyoutClause=45000000, value=40000000,
                   dailyChange=0),
            player(name="Sube", buyoutClause=45000000, value=40000000,
                   dailyChange=1000000),
        ]
        ordered = sorted(rows, key=lambda row: radar_sort_key(row, NOW))
        self.assertEqual([row["name"] for row in ordered], ["Sube", "Sin subida"])


class RadarCopyTests(unittest.TestCase):
    def test_action_matches_the_group(self):
        self.assertEqual(radar_action(player(), NOW), "Ver ficha y clausular")
        self.assertEqual(radar_action(player(clauseLockedUntil="2026-11-19T18:00:00Z"), NOW),
                         "Vigilar · se abre pronto")
        self.assertEqual(radar_action(player(clauseLockedUntil="2026-11-25T12:00:00Z"), NOW),
                         "Esperar a que se desbloquee")
        self.assertEqual(radar_action(player(buyoutClause=None), NOW), "Sin cláusula utilizable")

    def test_why_prefers_signals_then_compares_clause_to_value(self):
        self.assertEqual(radar_why(player(signals=["Titular", "Precio al alza"])),
                         "Titular · Precio al alza")
        self.assertEqual(radar_why(player(buyoutClause=30000000)),
                         "Cláusula igual o inferior al valor de liga")
        self.assertEqual(radar_why(player(buyoutClause=60000000)),
                         "Cláusula +20,000,000 € frente al valor de liga")
        self.assertEqual(radar_why(player(value=None)), "Datos insuficientes para priorizarlo")

    def test_why_uses_the_trend_label_when_there_are_no_signals(self):
        row = player(signals=[], priceTrend={"phase": "frenando", "label": "Baja menos que antes"})
        self.assertEqual(radar_why(row), "Baja menos que antes")


def trend(phase, days=3, daily=1_000_000):
    return {"phase": phase, "dailyChange": daily, "daysToFlat": days,
            "label": "Baja menos que antes"}


class ClauseAdviceTests(unittest.TestCase):
    def test_unavailable_clauses_are_never_recommended(self):
        self.assertEqual(clause_advice(player(buyoutClause=None), NOW)["action"], "No disponible")
        self.assertEqual(clause_advice(player(shielded=True), NOW)["action"], "No disponible")
        self.assertEqual(clause_advice(player(value=None), NOW)["action"], "No disponible")
        self.assertEqual(clause_advice(player(clauseLockedUntil="2026-11-25T12:00:00Z"), NOW)["action"],
                         "No disponible")

    def test_clause_below_value_is_a_buy(self):
        advice = clause_advice(player(buyoutClause=30000000), NOW)
        self.assertEqual(advice["action"], "Comprar")
        self.assertEqual(advice["tone"], "good")

    def test_clause_below_value_with_slowing_fall_buys_with_caution(self):
        advice = clause_advice(player(buyoutClause=30000000,
                                      priceTrend=trend("frenando", days=4, daily=-500000)), NOW)
        self.assertEqual(advice["action"], "Comprar con cautela")
        self.assertIn("4 días", advice["reason"])

    def test_clause_below_value_with_accelerating_fall_waits(self):
        advice = clause_advice(player(buyoutClause=30000000,
                                      priceTrend=trend("acelerando", daily=-500000)), NOW)
        self.assertEqual(advice["action"], "Esperar")
        self.assertEqual(advice["tone"], "watch")

    def test_short_overprice_on_a_rise_is_watched(self):
        advice = clause_advice(player(buyoutClause=46000000,
                                      priceTrend=trend("subiendo", daily=1000000)), NOW)
        self.assertEqual(advice["action"], "Vigilar")
        self.assertIn("6 días", advice["reason"])

    def test_long_overprice_on_a_rise_is_rejected(self):
        advice = clause_advice(player(buyoutClause=90000000,
                                      priceTrend=trend("subiendo", daily=1000000)), NOW)
        self.assertEqual(advice["action"], "No comprar")
        self.assertEqual(advice["tone"], "bad")

    def test_overprice_with_a_slowing_fall_waits_for_the_rebound(self):
        advice = clause_advice(player(buyoutClause=60000000,
                                      priceTrend=trend("frenando", days=5, daily=-500000)), NOW)
        self.assertEqual(advice["action"], "Esperar")
        self.assertIn("5 días", advice["reason"])

    def test_overprice_with_a_constant_or_accelerating_fall_is_not_a_buy(self):
        for phase in ("acelerando", "estable"):
            with self.subTest(phase=phase):
                advice = clause_advice(player(buyoutClause=60000000,
                                              priceTrend=trend(phase, daily=-500000)), NOW)
                self.assertEqual(advice["action"], "No comprar")


if __name__ == "__main__":
    unittest.main()
