import unittest
from datetime import timezone

from fantasy_advisor.web import (
    _clause_raise_cost,
    _daily_rewards,
    _kickoff_datetime,
    _money_estimate,
    _money_flows,
    _payload_etag,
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


if __name__ == "__main__":
    unittest.main()
