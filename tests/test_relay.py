from collections import Counter
import unittest

from plcbench.probes.relay import cases, render, stats


class Relay(unittest.TestCase):
    def test_balanced_and_same_count_controls(self):
        rows = list(cases())
        self.assertEqual(Counter(r["a"] != r["b"] for r in rows), {True: 18, False: 18})
        self.assertEqual(len({r["id"] for r in rows}), 36)
        self.assertEqual(len({render(r, "F", False) for r in rows}), 2)
        for r in rows:
            if r["kind"] == "same_count":
                self.assertEqual(sum(r["a"]), sum(r["b"]))
                self.assertNotEqual(r["a"], r["b"])

    def test_constant_zero_cannot_pass_both_mappings(self):
        s = stats([dict(p=[0, 1], answer=int(r["a"] != r["b"]), keys=[]) for r in cases()])
        self.assertEqual((s["forward"], s["reverse"], s["both"]), (18, 18, 0))
