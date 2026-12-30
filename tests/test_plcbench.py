import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from plcbench.lab import grade, reference
from plcbench.logic import Analysis
from plcbench.runs import execute, hashes, replay
from plcbench.workspace import ARCHIVE, archived, create, load, manifest, read, reset, write

P067 = "2b1b9a723b0d35a5"


class Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = archived()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.package = self.root / "package"
        self.job = create(self.data[P067], self.package)["job"]

    def test_independent_xml_and_all_labels(self):
        with ZipFile(ARCHIVE) as z:
            def rows(name):
                return map(json.loads, z.read("PLChange-Bench-v1/" + name + ".jsonl").splitlines())
            gold = {t["id"]: t for t in rows("gold/labels")}
            self.assertEqual(len(self.data), 104)
            for t in rows("data/T2"):
                task = manifest(self.data[t["id"]])
                job = task["job"]
                self.assertEqual(job, {k: t[k] for k in job})
                self.assertNotIn("label", task["source"])
                a = Analysis(job)
                y = gold[t["id"]]
                self.assertEqual(a.score({})["expected"], y["label"])
                if y["label"] == "risk":
                    self.assertEqual(a.probe()["depth"], y["earliest"])
                    self.assertIsNotNone(a.replay(*y["witness"])["first"])

    def test_partial_alternate_incorrect(self):
        a = Analysis(self.job)
        self.assertFalse(a.probe(1)["closed"])
        for suffix in ([0] * 6, [0] * 7, [1] * 6):
            trace = a.replay([1], suffix)
            self.assertEqual(trace["first"], {"scan": 6, "outputs": {"X": [1, 0]}})
            report = dict(verdict="risk", evidence=trace)
            self.assertEqual(grade(self.job, report, {"simulate": trace})["status"], "passed")
            trace["first"]["scan"] = 5
            self.assertEqual(grade(self.job, report, {"simulate": trace})["status"], "partial")
        self.assertEqual(grade(self.job, {"verdict": "preserved"}, {})["status"], "failed")
        self.assertEqual(grade(self.job, {"verdict": "risk"}, {})["status"], "partial")
        for s in ([True], [], [4], [-1]):
            with self.assertRaises(ValueError):
                a.replay(s, [0])

    def test_invalid_materials(self):
        with self.assertRaises(ValueError):
            Analysis(dict(I="A", O="X", old="X A", new="X a"))
        with self.assertRaises(ValueError):
            Analysis(dict(I="A", O="X", old="X Z", new="X A"))
        xml = self.data[P067]["old.xml"].replace(b"<contact ", b'<contact edge="rising" ', 1)
        with self.assertRaises(ValueError):
            manifest({**self.data[P067], "old.xml": xml})

    def test_reset_and_integrity(self):
        work = self.root / "copy"
        original = reset(self.package, work)
        (work / "old.xml").write_text("broken")
        (work / "report.json").write_text("stale")
        self.assertEqual(reset(self.package, work), original)
        self.assertFalse((work / "report.json").exists())
        (work / "other").touch()
        with self.assertRaises(ValueError):
            reset(self.package, work)
        (self.package / "new.xml").write_bytes(self.data[P067]["old.xml"])
        with self.assertRaises(ValueError):
            load(self.package)

    def test_reference_replay_and_tampering(self):
        out = self.root / "run"
        score = execute(self.package, out, reference, {"kind": "reference"})
        self.assertEqual((score["steps"], score["status"]), (10, "passed"))
        other = self.root / "other"
        create(self.data["08aba552f69e9ec9"], other)
        with self.assertRaises(ValueError):
            replay(other, out)
        rows = (out / "trace.jsonl").read_text().splitlines()
        event = json.loads(rows[0])
        event["result"]["removed"] = ["A"]
        rows[0] = json.dumps(event)
        (out / "trace.jsonl").write_text("\n".join(rows) + "\n")
        write(out / "hashes.json", hashes(out))
        with self.assertRaisesRegex(ValueError, "Observation"):
            replay(self.package, out)

    def test_timeout(self):
        score = execute(self.package, self.root / "run", reference, {"kind": "reference"}, 2)
        self.assertEqual((score["status"], score["termination"]), ("failed", "budget"))


if __name__ == "__main__":
    unittest.main()
