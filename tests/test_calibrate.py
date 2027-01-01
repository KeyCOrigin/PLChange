import unittest
from plcbench.probes.calibrate import fit, decide, calibrate


class Calibration(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(n=n, group=str(n), key=(n, x), x=x, target=x % 2, score=10 + x % 2,
                          zero=1) for n in (4, 16, 64) for x in range(4)]

    def test_constant_prediction_but_separable(self):
        pred, groups, report = calibrate(self.rows)
        self.assertEqual(report["overall"]["zero_correct"], 6)
        self.assertEqual(report["overall"]["correct"], 12)
        self.assertEqual(report["overall"]["separable"], 3)
        self.assertEqual(report["overall"]["all_correct"], 3)
        self.assertTrue(all(r["threshold"] == 10.5 for r in pred))
        self.assertTrue(all(r["high"] == [0, 0] for r in groups))

    def test_held_scores_cannot_move_their_own_threshold(self):
        for r in self.rows[:4]:
            r["score"] = 30 - r["x"] % 2
        report = calibrate(self.rows)[2]
        fold = report["by_length"][4]
        self.assertEqual((fold["threshold"], fold["correct"], fold["reversed"]), (10.5, 2, 1))
        self.rows[0]["key"] = self.rows[5]["key"]
        with self.assertRaises(ValueError):
            calibrate(self.rows)

    def test_tie_rule_and_preference_for_zero(self):
        self.assertIsNone(decide(0.5, 0.5))
        self.assertEqual(fit([dict(score=1, target=0), dict(score=1, target=1)]), 0)
