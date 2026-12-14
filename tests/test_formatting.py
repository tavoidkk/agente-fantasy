import unittest

from fantasy_advisor.formatting import format_countdown, format_duration, seconds_until


class FormattingTests(unittest.TestCase):
    def test_seconds_until_uses_target_minus_now(self):
        self.assertEqual(seconds_until("2026-11-20T00:00:00Z", "2026-11-19T23:59:30Z"), 30)
        self.assertEqual(seconds_until("2026-11-19T23:00:00Z", "2026-11-20T00:00:00Z"), -3600)
        self.assertIsNone(seconds_until("no es una fecha", "2026-11-19T00:00:00Z"))

    def test_format_duration_uses_hh_mm_ss_until_a_full_day(self):
        self.assertEqual(format_duration(0), "00:00:00")
        self.assertEqual(format_duration(59), "00:00:59")
        self.assertEqual(format_duration(3600 + 60 + 5), "01:01:05")
        self.assertEqual(format_duration(86399), "23:59:59")
        self.assertEqual(format_duration(86400), "1 d 00:00:00")
        self.assertEqual(format_duration(90061), "1 d 01:01:01")

    def test_format_duration_never_invents_a_negative_clock(self):
        self.assertEqual(format_duration(-5), "00:00:00")
        self.assertEqual(format_duration(None), "--:--:--")

    def test_format_countdown_labels_expired_and_invalid(self):
        now = "2026-11-19T12:00:00Z"
        self.assertEqual(format_countdown("2026-11-19T11:00:00Z", now), "Disponible")
        self.assertEqual(format_countdown("2026-11-19T13:30:00Z", now), "01:30:00")
        self.assertEqual(format_countdown("2026-11-21T12:00:00Z", now), "2 d 00:00:00")
        self.assertEqual(format_countdown("sin fecha", now), "Sin dato")
        self.assertEqual(format_countdown("2026-11-19T13:00:00Z", now,
                                          expired="Comenzado", invalid="Sin hora"), "01:00:00")


if __name__ == "__main__":
    unittest.main()
