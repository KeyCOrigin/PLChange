from collections import Counter
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from plcbench.ldagent import evaluate
from plcbench.ldcheck import compare
from plcbench.openplc import LD
from plcbench.refit import apply, extended_neighbors, prepare
from plcbench.transfer import DATA, Trial
from plcbench.workspace import ROOT, read, sha
from scripts.holdout import FIRST, intake
from scripts.ranker_study import dataset, train
from scripts.recheck import confirm_seal


class Transfer(unittest.TestCase):
    def test_seal_and_baselines(self):
        cfg = intake()
        self.assertEqual((cfg["mode"], cfg["budget"]), ("probe", 8))
        confirm_seal()
        self.assertEqual(len(read(DATA/"jobs.json")), 10)
        self.assertFalse(read(FIRST/"model/vote-majority/08.json")["result"]["passed"])

    def test_restricted_bytes_and_controls(self):
        p = Trial("garage-remote")
        self.assertEqual(p.template.inferred, [[2, "ready"], [6, "ready"]])
        self.assertEqual(p.template.render(), p.original)
        with self.assertRaises(ValueError):
            apply(p, p.template, [{"site": "r1n2", "variant": "negated"}])
        action = next(p.actions(p.template))
        with self.assertRaises(ValueError):
            apply(p, p.template, [action, action])
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/"copy"
            shutil.copytree(p.src, folder)
            (folder/LD).write_bytes(p.original.replace(b'"variant": "default"', b'"variant": "negated"', 1))
            with self.assertRaises(ValueError):
                p.reopen(folder)
            (folder/LD).write_bytes(p.original)
            mapping = folder/"devices/pin-mapping.json"
            mapping.write_bytes(mapping.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                p.reopen(folder)

    def test_apply_simultaneous_bind_and_flip(self):
        p = Trial("station-green")
        edits = [{"site":"r1n2", "bind":"fail_flag"}, {"site":"r1n2", "variant":"negated"}]
        self.assertEqual(apply(p,p.template,edits),apply(p,p.template,edits[::-1]))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/"work"
            shutil.copytree(p.src, folder)
            (folder/LD).write_bytes(apply(p, p.template, edits))
            self.assertTrue(compare(p.name, p.reopen(folder))["passed"])
            self.assertFalse(compare(p.name, p.template)["passed"])

    def test_probe_boundaries_and_escalation(self):
        p = Trial("vote-majority")
        tests = []
        evaluate(p, p.template, tests)
        self.assertEqual(len(extended_neighbors(tests)), 6)
        args = (p, [p.template], {sha(p.original)}, tests, True, True, Counter())
        regular, _ = prepare(*args)
        paired, _ = prepare(*args, "paired")
        self.assertEqual(len(regular["candidates"]), 9)
        self.assertEqual(len(paired["candidates"]), 12)
        self.assertTrue(all(not c["known"][0] for c in regular["candidates"]))
        self.assertTrue(any(c["known"][0] for c in paired["candidates"]))
        q = Trial("vote-equal")
        tests = []
        evaluate(q, q.template, tests)
        gated, _ = prepare(q, [q.template], set(), tests, True, True, Counter(), "paired")
        self.assertTrue(all(len(c["actions"]) <= 2 for c in gated["candidates"]))

    def test_tied_parents_choose_fewer_prior_attempts(self):
        old = read(ROOT/"evidence/23-refit/joint/vote-majority/04.json")
        new = read(ROOT/"evidence/24-balanced/joint/vote-majority/04.json")
        self.assertEqual((old["base"],new["base"]), (1,3))
        self.assertTrue(new["result"]["passed"])
        self.assertFalse(old["result"]["passed"])
        for r in (old,new):
            for tag in ("known","local"):
                self.assertEqual(sum(r["parents"][1][tag]), sum(r["parents"][3][tag]))

    def test_separate_training_and_clipping(self):
        prior = [r for k in ("latch", "switches", "conveyor") for r in dataset(k, True)]
        self.assertEqual(len(prior), 42)
        self.assertFalse({r["task"] for r in prior} & set(read(DATA/"jobs.json")))
        original, clipped = train(prior, 3, 0), train(prior, 3, 0, .1)
        self.assertEqual(original[0], clipped[0])
        self.assertNotEqual(original[-1], clipped[-1])
