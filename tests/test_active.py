import unittest
from itertools import combinations
from random import Random

from plcbench.verification.active import plan, follow
from plcbench.verification.active_logs import query


class Active(unittest.TestCase):
    def test_exhaustive_price(self):
        rng = Random(109)
        for _ in range(80):
            n = rng.randint(2, 7)
            labels = [rng.randrange(2) for _ in range(n)]
            cols = {k: [rng.randrange(3) for _ in labels] for k in "abcd"}
            prices = {k: rng.randint(1, 4) for k in cols}

            def brute(rows, options):
                if len({labels[i] for i in rows}) <= 1:
                    return 0
                costs = []
                for k in options:
                    groups = [tuple(i for i in rows if cols[k][i] == v) for v in range(3)]
                    if max(map(len, groups)) < len(rows):
                        costs.append(prices[k]+max(brute(g, options-{k}) for g in groups))
                return min(costs, default=999)

            edges = [(i, j) for i, j in combinations(range(n), 2) if labels[i] != labels[j]]
            fixed = min((sum(prices[k] for k in subset) for m in range(5) for subset in combinations(cols, m)
                         if all(any(cols[k][a] != cols[k][b] for k in subset) for a, b in edges)), default=999)
            p = plan(labels, cols, prices)
            if fixed == 999:
                self.assertEqual(p["status"], "unresolved")
            else:
                self.assertEqual(p["cost"], brute(range(n), set(cols)))
                self.assertEqual(p["fixed_cost"], fixed)
                for i in range(n):
                    self.assertEqual(follow(p["tree"], {k: v[i] for k, v in cols.items()})["label"], labels[i])

    def test_adaptation(self):
        p = plan([0, 1, 0, 1], dict(group=[0, 0, 1, 1], x=[0, 1, 0, 0], y=[1, 1, 0, 1]))
        self.assertEqual((p["cost"], p["fixed_cost"]), (2, 3))

    def test_budget(self):
        self.assertEqual(plan([0, 1], {"a": [0, 1]}, limit=1)["reason"], "budget")
        self.assertEqual(plan([0, 1], {})["reason"], "indistinguishable")
        self.assertEqual(plan([], {})["status"], "inconsistent")
        self.assertRaises(ValueError, plan, [1], {"x": [0]}, {"x": 0})

    def test_closed_loop(self):
        g = dict(worlds=[dict(stage=i, times=list(range(16)), original="0"*16, replica="0"*8+str(i)+"0"*7)
                         for i in (0, 1)])
        args = g, "0"*16
        self.assertEqual(query(*args)["read"], "backup.q0@8")
        self.assertEqual(query(*args, given={"backup.q0@8": 1})["label"], 1)
        self.assertEqual(query(*args, sources=["time"])["status"], "unresolved")
        self.assertEqual(query(*args, given={"backup.q0@8": 3})["status"], "inconsistent")
