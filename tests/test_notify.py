import unittest
from datetime import datetime
from jobpipe.notify import plan_notifications, send


def at(h, m=0, d=12):
    return datetime(2026, 12, d, h, m)


class NotifyTest(unittest.TestCase):
    def test_summary_not_before_7(self):
        self.assertEqual(plan_notifications([], at(6, 59), set()), [])

    def test_summary_once_per_day(self):
        first = plan_notifications([], at(7, 5), set())
        self.assertEqual([k for k, _, _ in first], ["summary-2026-12-12"])
        self.assertEqual(plan_notifications([], at(7, 20), {"summary-2026-12-12"}), [])

    def test_summary_after_late_wake(self):
        self.assertEqual(len(plan_notifications([], at(10, 30), set())), 1)

    def test_followup_count_excludes_lead_and_skipped(self):
        apps = [{"id": s, "status": s, "next": "2026-12-01", "company": "C", "role": "R"}
                for s in ("submitted", "lead", "skipped")]
        (_, _, body), = plan_notifications(apps, at(8), set())
        self.assertIn("1 follow-up", body)

    def _iv(self, when):
        return [{"id": "a1", "status": "interview", "company": "Northwind Labs", "role": "QA", "interview": when}]

    def test_interview_in_60_min_fires_once(self):
        apps = self._iv("2026-12-12T15:00")
        got = plan_notifications(apps, at(14, 0), {"summary-2026-12-12"})
        self.assertEqual([k for k, _, _ in got], ["iv-a1-2026-12-12T15:00"])
        self.assertEqual(plan_notifications(apps, at(14, 15), {"summary-2026-12-12", got[0][0]}), [])

    def test_interview_past_not_fired(self):
        self.assertEqual(plan_notifications(self._iv("2026-12-12T13:00"), at(14), {"summary-2026-12-12"}), [])

    def test_interview_in_3h_not_yet(self):
        self.assertEqual(plan_notifications(self._iv("2026-12-12T17:00"), at(14), {"summary-2026-12-12"}), [])

    def test_send_passes_text_as_argv(self):
        seen = {}

        def fake(args, **kw):
            seen["args"], seen["kw"] = args, kw
        title = 'Interview: O\'Brien "QA" 🚀'
        send(title, "x", run=fake)
        self.assertIsInstance(seen["args"], list)
        self.assertEqual(seen["args"][-2:], [title, "x"])
        self.assertNotEqual(seen["kw"].get("shell"), True)


if __name__ == "__main__":
    unittest.main()


class NoReplyNotDueTest(unittest.TestCase):
    def test_no_reply_cards_do_not_count_as_follow_ups(self):
        apps = [{"id": "a", "status": "noreply", "next": "2026-12-01"}, {"id": "b", "status": "submitted", "next": "2026-12-01"}]
        body = plan_notifications(apps, at(8), set())[0][2]
        self.assertIn("1 follow-up due", body)
