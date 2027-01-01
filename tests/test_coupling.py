import unittest
from collections import Counter
from plcbench.audit.exp104 import cases, regime
from plcbench.networks.sim import logic


class Coupling(unittest.TestCase):
    def test_regimes(self):
        counts = Counter(regime(x, y) for x in range(4) for y in range(4))
        self.assertEqual(counts, dict(tied=4, complement=2, constant_opposite=2, one_fixed=8))

    def test_tautology(self):
        expr = ["or", ["port", 0], ["not", ["port", 1]]]
        self.assertEqual([logic(expr, i, []) for i in range(4)], [1, 1, 0, 1])
        net = dict(ports=2, blocks=[["ton", 60000, expr], ["tof", 120000, ["q", 0]]])
        jobs = list(cases(net))
        self.assertEqual(len({r["probe"] for r in jobs}), 5150)
