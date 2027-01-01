from collections import Counter
import unittest

from plcbench.probes.collab_score import action, assess, execute, judgment, routing
from plcbench.probes.collab_plan import cases, prompts
from plcbench.probes.collab_verify import verify


class Collaboration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.truth, cls.trials = verify()

    def test_actual_reading_changes_answer_only_on_sufficient_field(self):
        for trial in self.trials:
            field = trial["field"]
            self.assertEqual(execute(trial, field), [1, 0])
            self.assertEqual(execute(trial, None), [None, None])
            self.assertEqual(execute(trial, "m" if field == "Q" else "Q"), [None, None])

    def test_design_and_ambiguity(self):
        self.assertEqual(self.data, cases())
        self.assertEqual(len(self.truth), 72)
        self.assertEqual(Counter(t["field"] for t in self.trials), {"Q": 24, "m": 24})
        self.assertEqual(action(0, False), action(1, True))
        self.assertIsNone(action(None, False))

    def test_fixed_digit_fails_reversal(self):
        _, tasks = prompts(self.data)
        calls = {(row["id"], row["view"], row["reverse"]): 0 for row in tasks}
        self.assertEqual(len(calls), 504)
        rows, results = assess(self.data, self.truth, self.trials, calls)
        judge = judgment([r for r in rows if r["view"] == "H"])
        self.assertEqual((judge["correct"], judge["triples"]), (48, 0))
        for view, expected in (("compare", 48), ("R", 0), ("always_Q", 24)):
            report = routing([r for r in results if r["view"] == view])
            self.assertEqual(report["both"], expected)
