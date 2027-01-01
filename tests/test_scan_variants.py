import unittest
from plcbench.audit.exp102 import compare, variants
from plcbench.networks.sim import simulate, difference


class ScanVariants(unittest.TestCase):
    def test_positive_gaps_dedup(self):
        net = dict(blocks=[["ton", 1, ["port", 0]], ["tof", 2, ["q", 0]]], ports=1)
        rows = list(variants(net))
        self.assertEqual(len(rows), len({r["probe"] for r in rows}))
        for r in rows:
            times = r["times"]
            self.assertTrue(all(a < b for a, b in zip(times, times[1:])))
            self.assertEqual(times[0], 0)
        self.assertEqual({1, 2, 20}, {r["times"][1] for r in rows if not r["delta"]})

    def test_timing_or_existence(self):
        job = dict(origin="original", key="k", base="b", probe="b")
        scores = list(compare([dict(job, first=[2, 0], delta=0), dict(job, first=[1, 1], delta=1)]))
        self.assertTrue(scores[0]["shift_only"])
        self.assertTrue(scores[1]["flip"])

    def test_disconnect(self):
        net = dict(blocks=[["ton", 2, ["port", 0]], ["r_trig", 0, ["q", 0]]], ports=1)
        for cut_wire in (False, True):
            traces = [simulate(net, [1]*5, list(range(5)), 2, mask, cut_wire) for mask in (0, 1)]
            self.assertEqual(difference(*traces, 2), 0 if cut_wire else 1)
