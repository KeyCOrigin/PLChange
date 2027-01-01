import unittest
from itertools import product

from plcbench.audit.blocks import Block
from plcbench.audit.exp87 import index_for, measure


class HistoryCuts(unittest.TestCase):
    def test_exhaustive_against_explicit_suffixes(self):
        for b, policy in ((Block("CTU", pv=3, outer=1), "drop_outer"),
                          (Block("CTD", pv=1), "cv_only"),
                          (Block("TON", pt_ms=30, scan_ms=10), "reset"),
                          (Block("RS"), "full")):
            index = index_for(b, policy)
            for prefix in product(b.alphabet, repeat=4):
                possible = []
                for n in range(len(prefix) + 1):
                    finals = set()
                    for s in index.states:
                        t = index.engine.advance(s, prefix[len(prefix)-n:])
                        finals.add((index.engine.full[t], index.engine.full[b.migrate(t, policy)]))
                    if len(finals) == 1:
                        possible.append(n)
                k, fallback, prev = index.shortest(prefix)
                self.assertEqual((k, fallback), (possible[0], False) if possible else (len(prefix), True))
                self.assertEqual(index.conflict(prefix, k, prev) is None, k == 0)

    def test_high_reset_hidden_difference(self):
        r = measure(dict(id="case", block="CTU", PV=100, outer=1, policy="drop_outer", prefix=[1, 3]))
        self.assertEqual(r["results"]["paired"]["scans"], 2)
        self.assertEqual(r["results"]["one"]["scans"], 1)
        self.assertTrue(r["results"]["one"]["wrong_risk"])
        self.assertEqual(len(r["shorter_conflict"]["witness"]), 199)
        self.assertEqual(r["shorter_conflict"]["side"], "migrated")

    def test_empty_and_fallback(self):
        zero = index_for(Block("CTU", pv=0, outer=1), "drop_outer")
        self.assertEqual(zero.shortest([1])[:2], (0, False))
        unknown = index_for(Block("CTU", pv=10, outer=1), "drop_outer")
        self.assertEqual(unknown.shortest([0, 0])[:2], (2, True))
        with self.assertRaises(ValueError):
            unknown.shortest([])

    def test_unknown_start_proof_uses_the_entire_observation(self):
        row = dict(id="case", block="CTU", PV=10, outer=1, policy="drop_outer", prefix=[0, 0])
        proof = measure(row)["unknown_start_conflict"]
        self.assertEqual(proof["retained"], 2)
        b = Block.from_row(row)
        x, y = (b.run(start + tuple(row["prefix"])) for start in proof["starts"])
        if proof["side"] == "migrated":
            x, y = b.migrate(x, row["policy"]), b.migrate(y, row["policy"])
        self.assertEqual(b.replay(x, y, proof["witness"]), len(proof["witness"]))
        self.assertIsNone(measure(dict(row, prefix=[1, 3]))["unknown_start_conflict"])
