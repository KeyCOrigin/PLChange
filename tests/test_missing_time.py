import unittest
from plcbench.probes.missing_score import check
from plcbench.probes.missing_time import decode


class MissingTime(unittest.TestCase):
    item = dict(time_order=[1, 0], mask_order=[0, 1])

    def test_retry(self):
        pair = decode(self.item, ["001", "008", "111"])
        self.assertEqual([(1, 0), (0, 1)], [(p["time"], p["stage"]) for p in pair])
        out = check(dict(proposals=pair), [[0, 1], [2, 0]])
        self.assertTrue(out["covered"])
        self.assertFalse(out["precise"])
        self.assertEqual(len(decode(self.item, ["001", "002", "003"])), 1)

    def test_valid_rejections(self):
        pair = decode(self.item, ["011", "101"])
        out = check(dict(proposals=pair), [[0, 1], [2, 0]])
        self.assertEqual(out["absent"], [(0, 1), (1, 0)])
        with self.assertRaises(ValueError):
            decode(self.item, ["000"])
