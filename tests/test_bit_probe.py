import unittest

from plcbench.audit.common import grouped
from plcbench.probes.bit_score import evaluate, stats
from plcbench.probes.intervene import cases, render


class BitInterventions(unittest.TestCase):
    def test_factorial_and_controls(self):
        grouped_cases = grouped(cases(), lambda r: r["group"])
        self.assertEqual(len(grouped_cases), 36)
        for group in grouped_cases.values():
            self.assertEqual(len(group), 6)
            direct = sorted((r for r in group if not r["delayed"]), key=lambda r: r["x"])
            self.assertEqual(len({tuple(r["prefix"][:-2]) for r in direct}), 1)
            self.assertEqual([r["prefix"][-2:] for r in direct], [[x, 3] for x in range(4)])
            self.assertEqual(render(direct[0], "X"), render(direct[2], "X"))
            self.assertNotEqual(render(direct[0], "B"), render(direct[2], "B"))
            for r in group:
                if r["delayed"]:
                    self.assertEqual(evaluate(r, {"D": 0})["required"], [()])
                else:
                    b = r["x"] % 2
                    case = evaluate(r, dict(D=b, B=b, X=b, I=b))
                    self.assertEqual(case["label"], "risk" if b else "preserved")
                    self.assertEqual(case["pred"]["B"], case["label"])

    def test_metrics_distinguish_irrelevant_bit(self):
        rows = [evaluate(r, dict(D=r["x"] // 2, B=None, X=0, I=r["x"] % 2))
                for r in cases() if not r["delayed"]]
        summary = stats(rows)
        self.assertEqual(summary["I"]["all_correct"], 36)
        self.assertEqual(summary["B"]["ties"], 144)
        self.assertEqual(summary["D"]["changes_on_high"], 72)
        self.assertEqual(summary["D"]["changes_on_low"], 0)
        self.assertEqual(summary["discard"]["all_correct"], 0)
