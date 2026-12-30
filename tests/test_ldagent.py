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
