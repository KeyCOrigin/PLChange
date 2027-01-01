from itertools import combinations
from random import Random
import unittest

from plcbench.verification.campaign import solve, responses, audit, step


class Campaign(unittest.TestCase):
    def test_branch(self):
        table = {"split": [{0}, {0, 1}, {1}], "x": [{0}, {1}, {0, 1}], "y": [{0, 1}, {0}, {1}]}
        p = solve(table, 3)
        self.assertEqual(p["rounds"], 2)
        self.assertEqual(len(p["fixed"]), 3)
        audit(p, table, 3)
        self.assertEqual(step(p, table, 3, [("split", 0)])["test"], "x")
        self.assertEqual(step(p, table, 3, [("split", 1), ("y", 1)])["stage"], 2)
        self.assertEqual(step(p, table, 3, [("split", 2)])["status"], "inconsistent")

    def test_noise(self):
        table = {"a": responses([["0"*16, "0"*16, "0"*14+"22"]], 2)}
        p = solve(table, 2)
        self.assertEqual(p["status"], "unresolved")
        audit(p, table, 2)
        table["a"] = responses([["0"*16, "0"*16, "0"*13+"222"]], 2)
        self.assertEqual(solve(table, 2)["rounds"], 1)

    def test_compare_fixed(self):
        rng = Random(113)
        for _ in range(60):
            table = {k: [{rng.randrange(4) for _ in range(2)} for j in range(3)] for k in "abcd"}
            p = solve(table, 3)
            audit(p, table, 3)
            size = min((n for n in range(1, 5) for keys in combinations(table, n)
                        if all(any(table[k][i].isdisjoint(table[k][j]) for k in keys)
                               for i, j in combinations(range(3), 2))), default=None)
            self.assertEqual(len(p["fixed"]) if "fixed" in p else None, size)
