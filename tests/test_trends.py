import unittest

from fantasy_advisor.trends import price_trend


def ff(current, day1, day2=None, day3=None, day7=None, pct=None):
    result = {"current_value": current, "value_1d": day1}
    if day2 is not None:
        result["value_2d"] = day2
    if day3 is not None:
        result["value_3d"] = day3
    if day7 is not None:
        result["value_7d"] = day7
    if pct is not None:
        result["pct_1d"] = pct
    return result


class PriceTrendTests(unittest.TestCase):
    def test_slowing_fall_estimates_days_and_floor(self):
        trend = price_trend(ff(100, 110, 125, day3=140, day7=200))
        self.assertEqual(trend["direction"], "down")
        self.assertEqual(trend["phase"], "frenando")
        self.assertEqual(trend["label"], "Baja menos que antes")
        self.assertEqual(trend["dailyChange"], -10)
        self.assertEqual(trend["previousDailyChange"], -15)
        self.assertEqual(trend["acceleration"], 5)
        self.assertEqual(trend["daysToFlat"], 2)
        self.assertEqual(trend["estimatedFloor"], 85)
        self.assertIn("2 días", trend["summary"])
        self.assertIn("suelo estimado", trend["summary"])
        self.assertEqual(trend["weekAverageChange"], -14.29)
        self.assertEqual(trend["confidence"], "Alta")

    def test_accelerating_fall_has_no_floor_estimate(self):
        trend = price_trend(ff(100, 110, 115))
        self.assertEqual(trend["phase"], "acelerando")
        self.assertEqual(trend["label"], "La caída se acelera")
        self.assertIsNone(trend["daysToFlat"])
        self.assertIsNone(trend["estimatedFloor"])
        self.assertIn("Sin señal de giro", trend["summary"])

    def test_constant_fall_does_not_claim_a_rebound(self):
        trend = price_trend(ff(100, 110, 120))
        self.assertEqual(trend["phase"], "acelerando")
        self.assertEqual(trend["label"], "La caída no se frena")
        self.assertIsNone(trend["daysToFlat"])

    def test_rising_price_is_labelled_up(self):
        trend = price_trend(ff(110, 100, 95, pct=10.0))
        self.assertEqual(trend["direction"], "up")
        self.assertEqual(trend["phase"], "subiendo")
        self.assertEqual(trend["dailyChange"], 10)
        self.assertEqual(trend["dailyPct"], 10.0)

    def test_flat_noise_is_not_a_trend(self):
        trend = price_trend(ff(1000, 1000.5, pct=-0.05))
        self.assertEqual(trend["direction"], "flat")
        self.assertEqual(trend["phase"], "estable")
        self.assertEqual(trend["label"], "Precio estable")
        self.assertIsNone(trend["daysToFlat"])

    def test_falling_without_history_is_not_presented_as_a_rebound(self):
        trend = price_trend(ff(100, 110))
        self.assertEqual(trend["phase"], "acelerando")
        self.assertEqual(trend["label"], "Baja sin freno confirmado")
        self.assertIsNone(trend["acceleration"])
        self.assertEqual(trend["confidence"], "Baja")

    def test_three_day_history_can_supply_the_missing_second_day(self):
        trend = price_trend(ff(100, 110, day3=140))
        self.assertEqual(trend["previousDailyChange"], -15)
        self.assertEqual(trend["acceleration"], 5)
        self.assertEqual(trend["phase"], "frenando")

    def test_projection_is_capped_at_thirty_days(self):
        trend = price_trend(ff(1000, 1010, 1020.1))
        self.assertEqual(trend["phase"], "frenando")
        self.assertIsNone(trend["daysToFlat"])
        self.assertIn("más de 30 días", trend["summary"])

    def test_missing_ff_data_returns_none(self):
        self.assertIsNone(price_trend(None))
        self.assertIsNone(price_trend({"current_value": 1000}))
        self.assertIsNone(price_trend({"current_value": 1000, "value_1d": 0}))


if __name__ == "__main__":
    unittest.main()
