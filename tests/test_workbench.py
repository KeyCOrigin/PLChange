from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from plcbench.workspace import ROOT, sha, read
from scripts import plchange
from scripts.failure_rank import corpus
from scripts.audit_model_runs import audit, AUDIT


class WorkbenchTest(unittest.TestCase):
    def test_nested_and_standard(self):
        for f in ["fixtures/holdout/Gearpro17/1.xml", "fixtures/feeds/solarfiretech/1.xml"]:
            with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
                work, out = Path(tmp)/"inputs", Path(tmp)/"export"
                src = ROOT/f
                plchange.stage(src, work)
                plchange.make(work, 4, True)
                with self.assertRaises(ValueError):
                    plchange.execute(work, "qwen-one", live=True)
                a = plchange.execute(work, "limit2", live=True)
                b = plchange.execute(work, "limit2", export=out)
                self.assertEqual(a, b)
                self.assertTrue(b)
                for r in b:
                    raw = (out/r["task"]/f"v{r['version']}.xml").read_bytes()
                    self.assertEqual(sha(raw), r["sha256"])
                    self.assertEqual(raw.replace(b'negated="true"', b'negated="false"'),
                                     src.read_bytes().replace(b'negated="true"', b'negated="false"'))
                (work/"original.xml").write_bytes(b"bad")
                with self.assertRaises(ValueError):
                    plchange.execute(work, "limit2")

    def test_task_directory_immutable(self):
        with TemporaryDirectory() as tmp:
            w = Path(tmp)/"new"
            f = ROOT/"fixtures/feeds/solarfiretech/1.xml"
            plchange.stage(f, w)
            with self.assertRaises(FileExistsError):
                plchange.stage(f, w)
            plchange.make(w, 1, True)
            (w/"tasks.json").write_text("[]")
            with self.assertRaises(ValueError):
                plchange.execute(w, "rule")

    def test_group_separation(self):
        test, _, pairs, train = corpus()
        self.assertEqual((len(train), len(pairs), len(test)), (59, 51, 85))
        test_templates = {t["template"] for t in test}
        for t in read(ROOT/"evidence/31-corpus/tasks.json"):
            if t["id"] in train:
                self.assertNotIn(t["template"], test_templates)

    def test_api_integrity(self):
        actions = read(AUDIT/"actions.json")
        self.assertEqual(audit(actions), read(AUDIT/"usage.json"))
        actions[next(iter(actions))] = "{}"
        with self.assertRaises(ValueError):
            audit(actions)
