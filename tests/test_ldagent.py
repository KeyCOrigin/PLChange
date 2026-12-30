from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from plcbench.ldagent import checksums, configuration, execute, restore, verify
from plcbench.openplc import LD, Project
from plcbench.workspace import read, write


class FileAgent(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.run = self.path / "run"
        self.options = configuration("serial", "development", 2, {"kind": "first"})

    def test_failed_candidate_replay_and_success_only_export(self):
        result = execute(self.run, self.options)
        self.assertEqual(result, verify(self.run))
        self.assertEqual(result["switches"]["status"], "budget")
        self.assertIsNone(result["switches"]["artifact"])
        with self.assertRaises(ValueError):
            restore(self.run, "switches", self.path / "bad")
        failed = restore(self.run, "switches", self.path / "failed", 1)
        self.assertFalse(failed["result"]["passed"])
        self.assertEqual(failed["result"], read(self.run / "switches/01.json")["result"])
        target = self.path / "success"
        good = restore(self.run, "latch", target)
        self.assertTrue(good["result"]["passed"])
        self.assertEqual(good["sha256"], result["latch"]["artifact"])
        self.assertNotEqual((target / "project" / LD).read_bytes(), Project("latch").original)
        with self.assertRaises(FileExistsError):
            restore(self.run, "latch", target)

    def test_recompute_feedback_and_patch_after_rehash(self):
        execute(self.run, self.options)
        report = self.run / "latch/01.json"
        saved = report.read_bytes()
        forged = read(report)
        forged["result"]["mismatches"] = 0
        write(report, forged)
        write(self.run / "hashes.json", checksums(self.run))
        with self.assertRaises(ValueError):
            verify(self.run)
        report.write_bytes(saved)
        (self.run / "latch/01.patch").write_text("unrelated")
        write(self.run / "hashes.json", checksums(self.run))
        with self.assertRaises(ValueError):
            verify(self.run)

    def test_feedback_chooses_earlier_parent_and_records_regression(self):
        options = configuration("history", "development", 5, {"kind": "first"})
        result = execute(self.run, options)
        self.assertGreater(result["switches"]["backtracks"], 0)
        second = read(self.run / "switches/02.json")
        self.assertEqual(second["base"], 0)
        self.assertEqual(second["regressions"], [True])
        self.assertEqual(result, verify(self.run))

    def test_replay_scores_instead_of_trusting_winner(self):
        from plcbench.workspace import ROOT
        import shutil
        shutil.copytree(ROOT / "evidence/13-feedback/ranked", self.run)
        self.assertEqual(verify(self.run)["latch"]["status"], "verified")
        file = self.run / "latch/01.json"
        data = read(file)
        data["ranking"][0]["decision"]["logits"]["Yes"] = 100
        write(file, data)
        write(self.run / "hashes.json", checksums(self.run))
        with self.assertRaises(ValueError):
            verify(self.run)

    def test_probe_retains_fix_for_both_retained_seeds(self):
        from plcbench.ldagent import neighbors

        result = execute(self.run, configuration("probe", "transfer", 2, {"kind": "first"}))
        self.assertEqual(verify(self.run), result)
        self.assertEqual(result["conveyor"]["status"], "verified")
        rows = [read(self.run / "conveyor" / f"{i:02d}.json") for i in range(3)]
        self.assertEqual(rows[2]["base"], 1)
        tests = rows[2]["diagnostics"]
        self.assertEqual(tests["probes"], neighbors([r["result"]["counterexample"] for r in rows[:2]]))
        self.assertEqual([sum(t["witnesses"]) for t in tests["results"]], [1, 1])
        self.assertEqual([sum(t["neighbors"]) for t in tests["results"]], [3, 5])
        self.assertEqual(rows[2]["result"]["transitions"], 1376)

    def test_save_previous_failure_when_next_action_is_interrupted(self):
        from unittest.mock import patch
        from plcbench.ldagent import choose

        calls = 0

        def interrupt(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise InterruptedError("test interruption")
            return choose(*args)

        with patch("plcbench.ldagent.choose", interrupt):
            with self.assertRaises(InterruptedError):
                execute(self.run, self.options)
        self.assertFalse(read(self.run / "latch/01.json")["result"]["passed"])
        self.assertTrue((self.run / "latch/01.patch").is_file())
        self.assertFalse((self.run / "summary.json").exists())

    def test_delivery_rejects_a_changed_file(self):
        from scripts.export_openplc import archive

        package = self.path / "test.zip"
        archive(package, {"project/pous/programs/main.ld": b"original"}, True)
        with self.assertRaises(ValueError):
            archive(package, {"project/pous/programs/main.ld": b"modified"}, False)
