import unittest
from itertools import product
from plcbench.audit.exp118 import eligible, inspect


class Bound(unittest.TestCase):
    def test_continue_arbitrary(self):
        for m, n in product(range(2), repeat=2):
            for u in product(range(2), repeat=8):
                self.assertLessEqual(inspect(m, n, list(u))["distance"], 2)

    def test_no_feedback(self):
        net = dict(blocks=[["ton", 100, ["port", 0]], ["r_trig", 0, ["q", 0]], ["r_trig", 0, ["q", 1]]])
        self.assertTrue(eligible(net))
        net["blocks"][0][2] = ["not", ["q", 2]]
        self.assertFalse(eligible(net))
