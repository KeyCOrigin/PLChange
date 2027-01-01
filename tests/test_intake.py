import unittest
from plcbench.audit.exp99 import select, sha, INTAKE, read, read_rows


class Intake(unittest.TestCase):
    def test_prior_and_fork_cannot_enter(self):
        hit = dict(path="a.st", repo="A/B", link="/blob/"+"c"*40+"/a.st", blob="d"*40, fork=False)
        seen = dict(repos=[sha(b"a/b")], blobs=["e"*40])
        for row in (hit, dict(hit, repo="C/D", blob="e"*40), dict(hit, repo="E/F", fork=True)):
            self.assertNotEqual(next(select([row], seen))["reason"], "kept")

    def test_frozen_selection(self):
        data = read_rows(INTAKE/"plan/selected.jsonl.gz")
        seen = read(INTAKE/"seen.json")
        self.assertEqual(len(data), len({s["blob"] for s in data}))
        self.assertTrue(all(s["reason"] == "kept" for s in select(data, seen)))
        self.assertEqual(len({s["repo"] for s in data}), 153)
