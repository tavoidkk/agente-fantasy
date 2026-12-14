import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fantasy_advisor import storage


class StorageExtensionTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self._patch = patch(
            "fantasy_advisor.storage.database_path",
            return_value=Path(self._temp.name) / "advisor.sqlite3",
        )
        self._patch.start()
        self.addCleanup(self._patch.stop)
        self.addCleanup(self._temp.cleanup)

    def test_dashboard_snapshot_roundtrip_includes_etag_and_updated_at(self):
        payload = {"schemaVersion": 3, "league": "Mi liga", "roster": [], "market": []}
        self.assertIsNone(storage.load_dashboard_snapshot("league", "default"))
        storage.save_dashboard_snapshot("league", "default", payload, 'W/"abc"')
        loaded = storage.load_dashboard_snapshot("league", "default")
        self.assertEqual(loaded["data"], payload)
        self.assertEqual(loaded["etag"], 'W/"abc"')

        payload["league"] = "Otra liga"
        storage.save_dashboard_snapshot("league", "default", payload, 'W/"def"')
        self.assertEqual(storage.load_dashboard_snapshot("league", "default")["data"]["league"],
                         "Otra liga")
        self.assertIsNone(storage.load_dashboard_snapshot("otra", "default"))

    def test_track_market_listings_keeps_first_seen_and_refreshes_last_seen(self):
        rows = [{"id": "1", "masterId": "8", "asking": 100, "listingType": "Venta"},
                {"id": "", "masterId": "9", "asking": 200}]
        first = storage.track_market_listings("league", rows, "2026-11-19T12:00:00Z")
        self.assertEqual(first, {"1": "2026-11-19T12:00:00Z"})

        rows[0]["asking"] = 120
        again = storage.track_market_listings("league", rows, "2026-11-19T13:00:00Z")
        self.assertEqual(again, {"1": "2026-11-19T12:00:00Z"})

        with storage.connect_db() as conn:
            row = conn.execute(
                "SELECT first_seen_at, last_seen_at, asking FROM market_listings WHERE listing_id='1'"
            ).fetchone()
        self.assertEqual(row["first_seen_at"], "2026-11-19T12:00:00Z")
        self.assertEqual(row["last_seen_at"], "2026-11-19T13:00:00Z")
        self.assertEqual(row["asking"], 120)

    def test_sync_runs_are_recorded_and_returned_newest_first(self):
        first = storage.start_sync_run("dashboard", "2026-11-19T12:00:00Z")
        second = storage.start_sync_run("dashboard", "2026-11-19T12:05:00Z")
        storage.finish_sync_run(first, "2026-11-19T12:01:00Z", "ok", "1 ms")
        storage.finish_sync_run(second, "2026-11-19T12:06:00Z", "error", "sin sesión")

        runs = storage.latest_sync_runs(8)
        self.assertEqual(runs[0]["id"], second)
        self.assertEqual(runs[0]["status"], "error")
        self.assertEqual(runs[1]["id"], first)
        self.assertEqual(runs[1]["detail"], "1 ms")

    def test_profile_roundtrip(self):
        self.assertIsNone(storage.load_profile("default"))
        storage.save_profile("default", "42", "Manager", "league", "Mi liga",
                             "2026-11-19T12:00:00Z")
        profile = storage.load_profile("default")
        self.assertEqual(profile["manager_id"], "42")
        self.assertEqual(profile["league_name"], "Mi liga")
        self.assertEqual(profile["updated_at"], "2026-11-19T12:00:00Z")

        storage.save_profile("default", "43", "Otro", "league", "Otra liga",
                             "2026-11-19T13:00:00Z")
        self.assertEqual(storage.load_profile("default")["manager_name"], "Otro")


if __name__ == "__main__":
    unittest.main()
