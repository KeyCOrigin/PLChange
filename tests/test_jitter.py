import unittest
from plcbench.audit.exp98 import long_run, margins, request, split_clock
from plcbench.native.clocks import cases
from plcbench.verification.interval import analyze


class ClockAblations(unittest.TestCase):
    def test_constrained_time_lines_are_subsets(self):
        for row in list(cases())[::127]:
            if row["delta"]:
                continue
            a, b, c = [analyze(request(row, 1, m)) for m in ("uniform", "bounded", "box")]
            self.assertEqual(a["schedules"], 1)
            self.assertLessEqual(a["schedules"], b["schedules"])
            self.assertLessEqual(b["schedules"], c["schedules"])

    def test_split_clock_can_fake_a_fault(self):
        r = next(r for r in cases() if r["block"] == "TON" and r["pt_ms"] == r["scan_ms"]
                 and not r["delta"] and len(r["prefix"]) == 1)
        self.assertEqual(margins(r, "bounded")["threshold"], 1)
        failure = split_clock(r)
        self.assertNotEqual(failure["base"]["left"], failure["alt"]["left"])

    def test_long_merge_and_budget(self):
        r = long_run(512)
        self.assertGreater(r["result"]["schedules"], 10**195)
        self.assertEqual(r["limited"]["verdict"], "unresolved")
        self.assertNotIn("schedules", r["limited"])
