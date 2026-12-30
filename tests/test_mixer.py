from pathlib import Path
import tempfile
import unittest

from plcbench.logic import Analysis
from plcbench.runs import replay
from plcbench.workspace import ROOT, create, manifest, materials, read, reset
from scripts.swap_mixer import prepare


class Mixer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        prepare(self.root / "input")
        self.files = materials(self.root / "input")

    def test_workspace_swap_and_observations(self):
        package, work = self.root / "package", self.root / "work"
        t = create(self.files, package)
        archive = ROOT / "evidence/06-mixer"
        self.assertEqual(t, read(archive / "task.json"))
        self.assertEqual(t["job"]["new"], "G bAC;E G;F B")
        a = Analysis(t["job"])
        for v in a.domain:
            mixer = bool(v & 1 and not v & 2 and v & 4)
            alarm = bool(v & 2)
            for execute in (a.old, a.new):
                state = execute(frozenset(), v)
                self.assertEqual(("E" in state, "F" in state), (mixer, alarm))
        reset(package, work)
        (work / "new.xml").write_text("corrupt")
        self.assertEqual(reset(package, work), t)
        for policy in ("reference", "agent"):
            self.assertEqual(replay(package, archive / policy)["status"], "passed")

    def test_unsupported_schedule(self):
        xml = self.files["old.xml"].replace(b"PT0.01S", b"PT0.1S")
        with self.assertRaisesRegex(ValueError, "interval"):
            manifest({**self.files, "old.xml": xml})
