import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fantasy_advisor import web
from fantasy_advisor.web import (
    _PROGRESS_STEPS,
    _clause_raise_cost,
    _current_progress,
    _daily_rewards,
    _ff_cache_stale,
    _kickoff_datetime,
    _money_estimate,
    _money_flows,
    _payload_etag,
    _set_progress,
)


class PayloadEtagTests(unittest.TestCase):
    def test_etag_is_stable_for_equal_payloads_regardless_of_key_order(self):
        first = _payload_etag({"a": 1, "b": [2, 3]})
        second = _payload_etag({"b": [2, 3], "a": 1})
        self.assertEqual(first, second)
        self.assertTrue(first.startswith('W/"'))
        self.assertTrue(first.endswith('"'))

    def test_etag_changes_with_content(self):
        self.assertNotEqual(_payload_etag({"a": 1}), _payload_etag({"a": 2}))


class KickoffDatetimeTests(unittest.TestCase):
    def test_parses_iso_z_naive_space_and_epoch(self):
        self.assertEqual(_kickoff_datetime("2026-11-19T18:00:00Z").hour, 18)
        self.assertEqual(_kickoff_datetime("2026-11-19T18:00:00Z").tzinfo, timezone.utc)
        self.assertEqual(_kickoff_datetime("2026-11-19 18:00:00").hour, 18)
        self.assertEqual(_kickoff_datetime(1763560800).tzinfo, timezone.utc)

    def test_preserves_an_explicit_offset_instead_of_forcing_utc(self):
        result = _kickoff_datetime("2026-11-19T18:00:00+01:00")
        self.assertEqual(result.utcoffset().total_seconds(), 3600)

    def test_invalid_or_missing_values_never_invent_a_date(self):
        for value in (None, "", "sin fecha", True, False):
            self.assertIsNone(_kickoff_datetime(value))


class RivalMoneyTests(unittest.TestCase):
    """The rival balance is reconstructed from the activity feed (never published)."""

    def test_flows_debit_the_buyer_and_credit_the_seller(self):
        rows = [
            {"managerId": "A", "otherManagerId": "B", "type": 1, "amount": 10_000_000},   # traspaso
            {"managerId": "C", "otherManagerId": "", "type": 31, "amount": 5_000_000},    # mercado
            {"managerId": "A", "otherManagerId": "", "type": 33, "amount": 3_000_000},    # venta
            {"managerId": "B", "otherManagerId": "", "type": 6, "amount": 1_000_000},     # premio
        ]
        flows = _money_flows(rows)
        self.assertEqual(flows["A"], -10_000_000 + 3_000_000)
        self.assertEqual(flows["B"], 10_000_000 + 1_000_000)
        self.assertEqual(flows["C"], -5_000_000)

    def test_flows_ignore_codes_without_money_and_zero_amounts(self):
        rows = [
            {"managerId": "A", "type": 4, "amount": None},   # blindaje
            {"managerId": "A", "type": 9, "amount": 0},       # entra
            {"managerId": "A", "type": 7, "amount": None},   # alineacion
            {"managerId": "A", "type": None, "amount": 5_000_000},
        ]
        self.assertEqual(_money_flows(rows), {})

    def test_a_manager_never_pays_a_clause_to_himself(self):
        rows = [{"managerId": "A", "otherManagerId": "A", "type": 1, "amount": 7_000_000}]
        flows = _money_flows(rows)
        self.assertEqual(flows["A"], -7_000_000)

    def test_clause_raise_cost_counts_only_the_paid_half_above_the_floor(self):
        team = {"players": [
            {"buyoutClause": 30_000_000, "playerMaster": {"id": "p1", "marketValue": 12_000_000}},
            {"buyoutClause": 5_000_000, "playerMaster": {"id": "p2", "marketValue": 6_000_000}},
        ]}
        # p1: floor = 20 M, excess 10 M -> 5 M paid; p2: below floor -> nothing.
        self.assertEqual(_clause_raise_cost(team), 5_000_000)

    def test_estimate_combines_base_flows_rewards_and_raises(self):
        team = {"id": "T1", "manager": {"id": "M1"}, "players": []}
        flows = {"M1": -20_000_000}
        estimate = _money_estimate(team, flows, rewards=2_000_000)
        self.assertEqual(estimate["net"], -20_000_000)
        self.assertEqual(estimate["raises"], 0)
        self.assertEqual(estimate["estimate"], 100_000_000 - 20_000_000 + 2_000_000)

    def test_estimate_accepts_a_team_id_alias_for_the_manager_id(self):
        team = {"id": "T9", "players": []}
        estimate = _money_estimate(team, {"T9": 5_000_000}, rewards=0)
        self.assertEqual(estimate["estimate"], 105_000_000)

    def test_daily_rewards_use_the_oldest_activity_date(self):
        result = _daily_rewards(
            ["2026-12-01T10:00:00+01:00", "2026-12-08T10:00:00+01:00"],
            "2026-12-11T10:00:00+01:00")
        self.assertEqual(result, 10 * 100_000)

    def test_daily_rewards_are_zero_without_dates(self):
        self.assertEqual(_daily_rewards([], "2026-12-11T10:00:00+01:00"), 0)
        self.assertEqual(_daily_rewards(None, "2026-12-11T10:00:00+01:00"), 0)


class ProgressReportTests(unittest.TestCase):
    """The rebuild publishes an ordered, monotonic progress model for the UI."""

    def setUp(self):
        self._previous = web._dashboard_state.get("progress")

    def tearDown(self):
        web._dashboard_state["progress"] = self._previous

    def test_checkpoints_are_ordered_and_bounded(self):
        percentages = [pct for pct, _label in _PROGRESS_STEPS.values()]
        self.assertEqual(percentages, sorted(percentages))
        self.assertTrue(all(0 <= pct <= 100 for pct in percentages))
        self.assertEqual(set(_PROGRESS_STEPS), {
            "inicio", "sesion", "futbolfantasy", "plantilla", "actividad",
            "rivales", "mercado", "guardando",
        })

    def test_named_step_uses_its_checkpoint_and_label(self):
        _set_progress("actividad")
        progress = _current_progress()
        self.assertEqual(progress["step"], "actividad")
        self.assertEqual(progress["pct"], _PROGRESS_STEPS["actividad"][0])
        self.assertEqual(progress["label"], _PROGRESS_STEPS["actividad"][1])
        self.assertFalse(progress["indeterminate"])

    def test_explicit_percentage_is_clamped(self):
        _set_progress("actividad", pct=123)
        self.assertEqual(_current_progress()["pct"], 100.0)
        _set_progress("actividad", pct=-4)
        self.assertEqual(_current_progress()["pct"], 0.0)

    def test_indeterminate_phases_carry_a_message(self):
        _set_progress("futbolfantasy", indeterminate=True)
        progress = _current_progress()
        self.assertTrue(progress["indeterminate"])

    def test_custom_detail_overrides_the_default_label(self):
        _set_progress("actividad", detail="Leyendo la página 12")
        self.assertEqual(_current_progress()["label"], "Leyendo la página 12")


class FutbolFantasyCacheTests(unittest.TestCase):
    """FF sync must never block the panel: staleness picks the background path."""

    def _patch(self, price, lineup):
        return patch.multiple(
            "fantasy_advisor.web.storage",
            latest_price_sync=lambda: price, latest_lineup_sync=lambda: lineup)

    def test_missing_cache_is_stale(self):
        with self._patch(None, None):
            self.assertTrue(_ff_cache_stale())

    def test_fresh_cache_is_not_stale(self):
        now = datetime.now(timezone.utc).isoformat()
        with self._patch(now, now):
            self.assertFalse(_ff_cache_stale())

    def test_old_or_unparseable_cache_is_stale(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat()
        now = datetime.now(timezone.utc).isoformat()
        with self._patch(old, now):
            self.assertTrue(_ff_cache_stale())
        with self._patch("no-es-una-fecha", now):
            self.assertTrue(_ff_cache_stale())


if __name__ == "__main__":
    unittest.main()
