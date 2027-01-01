import unittest

from plcbench.verification.latent import identify, replay
from plcbench.audit.exp120 import evaluate


class Latent(unittest.TestCase):
    def test_adaptive_gain(self):
        labels = [0, 1, 0, 1]
        table = {k: [{i} for i in values] for k, values in
                 dict(setting=[0, 0, 1, 1], left=[0, 1, 0, 0], right=[1, 1, 0, 1]).items()}
        p = identify(labels, table)
        self.assertEqual((p["rounds"], len(p["fixed"])), (2, 3))
        self.assertGreater(replay(labels, table, p), 0)

    def test_consistency(self):
        table = {k: [{i} for i in v] for k, v in dict(setting=[0, 0, 1, 1, 1, 1],
                                                        reply=[0, 1, 1, 0, 1, 0]).items()}
        p = evaluate(table, 2)
        self.assertEqual(p["fixed"]["rounds"], 2)
        self.assertEqual(p["drifting"]["status"], "unresolved")
        self.assertEqual(evaluate({"reply": table["reply"]}, 2)["fixed"]["status"], "unresolved")
