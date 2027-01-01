import unittest

from plcbench.audit.exp121 import check_depth


class Depth(unittest.TestCase):
    def test_two_adaptive(self):
        worlds = [(pt, i) for pt in (1, 2) for i in range(3)]
        def col(values):
            return {w: {v} for w, v in zip(worlds, values)}
        result = check_depth(dict(split=col("000111"), left=col("012000"), right=col("111012")), [1, 2])
        self.assertIsNone(result["fixed"])
        self.assertIsNone(result["single"])
        self.assertEqual(result["adaptive"]["first"], "split")
        self.assertEqual(result["adaptive"]["second"], {"0":"left", "1":"right"})
        self.assertEqual(len(result["fixed_failures"]), 3)

    def test_single(self):
        result = check_depth({"x": {(10, i): {i} for i in range(3)}}, [10])
        self.assertEqual(result["single"], "x")
