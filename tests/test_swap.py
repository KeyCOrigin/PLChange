import unittest

from plcbench.audit.common import grouped
from plcbench.probes.swap_plan import cases
from plcbench.probes.swap_score import analyze, report


def experiment(strategy):
    rows = []
    for r in cases():
        scores = dict(zip(("X", "last"), strategy(r["bits"])))
        pred = {v: int(delta > 0) if delta else None for v, delta in scores.items()}
        wrong = [v for v, true in zip(("X", "last"), r["bits"][-2:]) if pred[v] != true]
        rows.append(dict(r, pred=pred, score=scores, wrong=wrong))
    groups = [analyze(g) for g in grouped(rows, lambda r: r["group"]).values()]
    return report(rows, groups)


class MatchedSwaps(unittest.TestCase):
    def test_query_follower(self):
        results = experiment(lambda b: (2 * b[-2] - 1, 2 * b[-1] - 1))
        self.assertTrue(results["passed"])
        s = results["overall"]
        self.assertEqual(s["direct_pairs"], 72)
        self.assertEqual(s["outcomes"]["both"], 72)
        self.assertEqual(s["X"]["penultimate"]["up"], 144)
        self.assertEqual(s["X"]["last"]["tie"], 144)
        self.assertEqual(s["last"]["swap_first"]["up"], 72)

    def test_fixed_position_and_count_shortcuts_fail(self):
        last = experiment(lambda b: (b[-1], b[-1]))
        self.assertFalse(last["passed"])
        self.assertEqual(last["overall"]["outcomes"]["one"], 72)
        total = experiment(lambda b: (sum(b), sum(b)))
        self.assertEqual(total["overall"]["outcomes"]["tie"], 72)
        self.assertEqual(total["overall"]["X"]["penultimate"]["up"], 144)
        self.assertEqual(total["overall"]["X"]["swap_first"]["tie"], 72)

    def test_rank_can_flip_without_correct_answers(self):
        s = experiment(lambda b: (1 + b[-2], 1 + b[-1]))["overall"]
        self.assertEqual(s["pass_groups"], 36)
        self.assertEqual(s["direct_pairs"], 0)
