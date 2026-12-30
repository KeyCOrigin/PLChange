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
