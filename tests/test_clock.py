import unittest

from plcbench.audit.common import grouped
from plcbench.audit.exp92 import cases, expected, first


class ScanJitter(unittest.TestCase):
    def test_one_ms_changes_a_paired_observation(self):
        items = [r for r in cases() if r["block"] == "TOF" and r["pt_ms"] == r["scan_ms"] == 10
                 and len(r["prefix"]) == 2]
        results = {r["delta"]: first(*expected(r)[1:]) for r in items}
        self.assertEqual((results[0], results[-1]), (0, 1))

    def test_shifts_preserve_endpoints_and_monotonicity(self):
        data = list(cases())
        self.assertEqual(len({r["id"] for r in data}), len(data))
        for items in grouped(data, lambda r: r["group"]).values():
            ref = items[0]["times"]
            for r in items:
                ts = r["times"]
                self.assertEqual((ts[0], ts[-1]), (ref[0], ref[-1]))
                self.assertTrue(all(a < b for a, b in zip(ts, ts[1:])))
                self.assertEqual(sum(a != b for a, b in zip(ref, ts)), int(r["delta"] != 0))

    def test_trigger_gate_is_only_visible_at_zero_pt(self):
        for r in cases():
            self.assertEqual(expected(r) == expected(r, False), r["pt_ms"] > 0)
