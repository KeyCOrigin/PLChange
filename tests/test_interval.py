import unittest
from itertools import product
from collections import Counter

from plcbench.verification.interval import analyze, trace


class IntervalWindows(unittest.TestCase):
    def setUp(self):
        self.job = dict(block="TOF", pt_ms=10, prefix=[1, 0], suffix=[0, 0],
                        windows=[[0, 0], [10, 10], [19, 21], [30, 30]], gap=[9, 11])

    def test_one_millisecond_reversal(self):
        info = analyze(self.job)
        self.assertEqual(info["first"], {"1": 1, "0": 2})
        self.assertEqual(info["examples"]["1"]["times"], [0, 10, 19, 30])
        self.assertEqual(analyze(dict(self.job, gap=[10, 10]))["verdict"], "none")
        self.assertEqual(analyze(dict(self.job, q="00"))["verdict"], "inconsistent")

    def test_counts_against_explicit_schedules(self):
        for kind, pt, word in product(("TON", "TOF"), (0, 2, 3, 7), product((0, 1), repeat=4)):
            r = dict(block=kind, pt_ms=pt, prefix=list(word[:2]), suffix=list(word[2:]), gap=[1, 3])
            expected = Counter()
            for a, b, c in product(range(1, 4), repeat=3):
                expected[str(trace(r, [0, a, a+b, a+b+c])["first"])] += 1
            self.assertEqual(expected, analyze(r)["first"])

    def test_invalid_and_truncated(self):
        self.assertEqual(analyze(self.job, limit=1)["verdict"], "unresolved")
        for bad in (dict(gap=[0, 1]), dict(windows=[None]), dict(policy="full"),
                    dict(q="x0"), dict(suffix=[]), dict(block="CTD")):
            with self.assertRaises(ValueError):
                analyze(dict(self.job, **bad))
