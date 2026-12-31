import unittest

from plcbench.core.data import t2_inputs
from plcbench.verification.crosscheck import backend, secondary_closure, validate_failure
from plcbench.verification.logic import Analysis
from plcbench.verification.migration import Checker


class MigrationTests(unittest.TestCase):
    def test_retest_then_search_and_verify_by_compiled_transitions(self):
        key = "2b1b9a723b0d35a5"
        split, job = t2_inputs()[key]
        checker = Checker(job, "boolean")
        scan = backend(key, job, split)
        history = [([1], [1] * 6)]
        failure = checker.test({"M": "0"}, history)
        self.assertEqual(failure["status"], "new_failure")
        extra = failure["counterexample"]
        self.assertNotEqual(extra["prefix"], history[0][0])
        self.assertEqual(extra["first"]["scan"], 6)
        validate_failure(scan, job, {"M": "0"}, extra)
        history.append((extra["prefix"], extra["suffix"]))
        self.assertEqual(checker.test({"M": "0"}, history)["status"], "retest_failed")
        rule = {"M": "M&N"}
        proof = checker.test(rule, history)
        self.assertEqual(proof["status"], "verified")
        second = secondary_closure(scan, job, rule)
        self.assertEqual(second, {"histories": 256, "pairs": 192, "checked": 768})
        self.assertEqual(second, {key: proof[key] for key in second})

    def test_crosscheck_all_accepted_updates(self):
        count = 0
        for key, (split, job) in t2_inputs().items():
            engine = Analysis(job)
            if engine.removed:
                continue
            proof = secondary_closure(backend(key, job, split), job, {})
            self.assertEqual(engine.probe()["closed"], proof is not None, key)
            count += 1
        self.assertEqual(count, 97)

    def test_rejected_cannot_be_repaired(self):
        checker = Checker(t2_inputs()["6f513ae2590890bd"][1], "boolean")
        with self.assertRaises(ValueError):
            checker.test({}, [])
