"""Dependency-free checks for workflow timing and ownership policy."""

import unittest
from datetime import datetime, timedelta, timezone

from app.domain.work_queue import deadline, may_assign, sla_details


class WorkQueuePolicyTests(unittest.TestCase):
    opened = datetime(2026, 4, 15, 12, 0, tzinfo=timezone.utc)

    def test_high_deadline(self):
        self.assertEqual(deadline(self.opened, "high"), self.opened + timedelta(hours=24))

    def test_medium_deadline(self):
        self.assertEqual(deadline(self.opened, "medium"), self.opened + timedelta(hours=72))

    def test_low_fallback(self):
        self.assertEqual(deadline(self.opened, "low"), self.opened + timedelta(days=7))
        self.assertEqual(deadline(self.opened, "unknown"), self.opened + timedelta(days=7))

    def test_exact_deadline_is_breach(self):
        result = sla_details(self.opened, "high", self.opened + timedelta(hours=24))
        self.assertEqual(result["sla_status"], "breached")
        self.assertEqual(result["remaining_seconds"], 0)

    def test_due_soon_boundary(self):
        self.assertEqual(sla_details(self.opened, "medium", self.opened + timedelta(hours=48))["sla_status"], "due_soon")
        self.assertEqual(sla_details(self.opened, "medium", self.opened + timedelta(hours=47))["sla_status"], "on_track")

    def test_breach_elapsed(self):
        result = sla_details(self.opened, "high", self.opened + timedelta(hours=25))
        self.assertEqual(result["sla_status"], "breached")
        self.assertEqual(result["remaining_seconds"], -3600)

    def test_naive_utc_and_offsets(self):
        self.assertEqual(deadline(self.opened.replace(tzinfo=None), "high"), deadline(self.opened, "high"))
        offset = self.opened.astimezone(timezone(timedelta(hours=5, minutes=30)))
        self.assertEqual(deadline(offset, "high"), deadline(self.opened, "high"))

    def test_analyst_claims_free_case(self):
        self.assertTrue(may_assign("a", None, "a", manager=False))

    def test_analyst_releases_own_case(self):
        self.assertTrue(may_assign("a", "a", None, manager=False))

    def test_analyst_cannot_steal_or_delegate(self):
        self.assertFalse(may_assign("a", "b", "a", manager=False))
        self.assertFalse(may_assign("a", None, "b", manager=False))
        self.assertFalse(may_assign("a", "b", None, manager=False))

    def test_manager_can_reassign(self):
        self.assertTrue(may_assign("a", "b", "c", manager=True))
        self.assertTrue(may_assign("a", "b", None, manager=True))


if __name__ == "__main__":
    unittest.main()
