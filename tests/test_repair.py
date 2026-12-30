import unittest
from copy import deepcopy
from pathlib import Path

from plcbench.crosscheck import apply_bits, validate_repairs
from plcbench.experiment import cases, DELAY, read_rows
from plcbench.migration import Checker, migrate, validate
from plcbench.repair import episode
from plcbench.workspace import ROOT

SOURCE = ROOT / "evidence/07-discovery/feedback"


class Repairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = cases()
        cls.seeds = {r["id"]: r for r in read_rows(SOURCE) if r["witness"]}

    def attempt(self, key, grammar="literal", budget=8):
        job = self.tasks[key][2]
        config = dict(policy={"kind": "first"}, grammar=grammar, budget=budget)
        row = episode(self.seeds[key], job, config)
        validate_repairs(row, job)
        return row

    def test_patches_only_modify_local_state(self):
        job = self.tasks[DELAY[-1]][2]
        for patch in ({"X": "0"}, {"M": "A"}, {"Q": "?"}, {"N": "open()"}, {"Z": "0"}):
            with self.assertRaises(ValueError):
                validate(job, patch)
        with self.assertRaises(ValueError):
            validate(self.tasks["6f513ae2590890bd"][2], {})
        snapshot = frozenset({"M"})
        for apply in (apply_bits, migrate):
            self.assertEqual(apply(snapshot, {"M": "N", "N": "M"}), {"N"})

    def test_passes_seed_but_fails_another_history(self):
        key = DELAY[-1]
        checker = Checker(self.tasks[key][2], "literal")
        seed = self.seeds[key]["witness"]
        outcome = checker.test({"M": "0"}, [(seed["prefix"], seed["suffix"])])
        self.assertEqual(outcome["status"], "new_failure")
        extra = outcome["counterexample"]
        self.assertNotEqual(extra["prefix"], seed["prefix"])
        self.assertEqual(extra["first"]["scan"], 6)
        result = checker.test({"M": "0"}, [(extra["prefix"], extra["suffix"])])
        self.assertEqual(result["status"], "retest_failed")

    def test_revision_and_negative_cases(self):
        row = self.attempt("two-tick-history")
        self.assertGreater(len(row["attempts"]), 1)
        self.assertEqual(row["artifact"]["mapping"], {"M": "Y"})
        damaged = deepcopy(row)
        damaged["attempts"][0]["validation"]["counterexample"]["first"]["scan"] = 11
        with self.assertRaises(ValueError):
            validate_repairs(damaged, self.tasks[row["id"]][2])
        limited = self.attempt("two-tick-history", budget=1)
        self.assertEqual(limited["status"], "budget")
        self.assertIsNone(limited["artifact"])
        impossible = self.attempt("parity-cache")
        self.assertEqual(impossible["status"], "no-fitting-rule")
        self.assertIsNone(impossible["artifact"])

    def test_boolean_composition(self):
        for key, expected in (("parity-cache", {"P": "M^N"}),
                              ("two-buffers", {"M": "M&R", "N": "N&R"}),
                              (DELAY[-1], {"M": "M&N"})):
            row = self.attempt(key, "boolean")
            self.assertEqual(row["artifact"]["mapping"], expected)
            self.assertGreater(len(row["attempts"]), 1)

    def test_corrupt_or_cross_task_artifacts(self):
        from plcbench.patches import retest
        key = DELAY[-1]
        patch = self.attempt(key, "boolean")["artifact"]
        case = (key, *self.tasks[key])
        self.assertTrue(retest(case, patch)["secondary"])
        with self.assertRaisesRegex(ValueError, "different task"):
            retest((DELAY[0], *self.tasks[DELAY[0]]), patch)
        with self.assertRaisesRegex(ValueError, "still fails"):
            retest(case, dict(patch, mapping={"M": "0"}))

    def test_failed_attempts_not_exported(self):
        import tempfile
        from plcbench.patches import process
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "patches"
            folder = ROOT / "evidence/08-literal"
            self.assertEqual(process(SOURCE, folder, dest)["reopened"], 4)
            self.assertFalse((dest / "parity-cache.json").exists())
            (dest / "extra.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "file set"):
                process(SOURCE, folder, dest, check=True)
