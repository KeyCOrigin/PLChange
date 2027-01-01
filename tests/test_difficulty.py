import unittest

from plcbench.audit.blocks import Block, solve
from plcbench.audit.common import archive, metrics
from plcbench.audit.exp83 import matched, temporal
from plcbench.audit.shallow import BLOCKS, FEATURES, features, fit, holdout


class OfflineAudit(unittest.TestCase):
    def test_timer_boundary_and_inactive_tof(self):
        for block in ("TON", "TOF"):
            for ms, ticks in ((0, 1), (20, 1), (25, 2), (5000, 250)):
                b = Block(block, pt_ms=ms, scan_ms=20)
                active = int(block == "TON")
                state = b.run([1 - active])
                for i in range(ticks + 1):
                    state, q = b.step(state, active)
                    self.assertEqual(q, active if i == ticks else 1 - active)
        off = Block("TOF", pt_ms=500, scan_ms=20)
        self.assertEqual(off.step(off.initial, 0), (off.initial, 0))

    def test_counter_edges_and_minimum(self):
        case = dict(block="CTD", PV=10, outer=1, policy="drop_both_edges")
        self.assertEqual(solve(dict(case, prefix=[1, 1]))["earliest"], 0)
        self.assertEqual(solve(dict(case, prefix=[2, 1]))["earliest"], 17)
        b = Block("CTU", pv=2)
        self.assertEqual(b.run([3, 1, 1, 0, 1])[0], 1)
        with self.assertRaises(ValueError):
            b.run([4])

    def test_labels_and_witnesses(self):
        gold = {r["id"]: r for r in archive("gold/labels")}
        for r in archive("data/micro"):
            y = gold[r["id"]]
            result = solve(r)
            self.assertEqual((result["label"], result["earliest"]), (y["label"], y["earliest"]))
            self.assertEqual(Block.from_row(r).replay(result["before"], result["after"], y["witness"]),
                             result["earliest"])

    def test_t2_against_archive(self):
        rows = temporal({r["id"]: r for r in archive("gold/labels")})
        test = [r for r in rows if r["split"] == "test"]
        self.assertEqual(len(test), 80)
        self.assertEqual([sum(r["pred"][f"k{k}"] == "risk" for r in test)
                          for k in range(1, 7)], [4, 5, 6, 7, 8, 9])
        self.assertEqual(sum(1 in r["unresolved"] for r in test), 15)

    def test_risk_scoring(self):
        m = metrics([("risk", "preserved"), ("rejected", "risk"), ("preserved", "preserved")])
        self.assertEqual((m["balanced"], m["n"], m["fn"]), (0.5, 3, 1))
        self.assertIsNone(m["precision"])
        self.assertIsNone(metrics([("risk", "risk")])["balanced"])

    def test_holdout_and_ties(self):
        self.assertEqual(fit([((0,), True), ((0,), False)]).answer, "preserved")
        data = [dict(block="CTD", id=str(i), PV=i // 2, policy="cv_only", outer=i % 2,
                     prefix=[i % 2]) for i in range(8)]
        labels = {str(i): "risk" if i % 2 else "preserved" for i in range(8)}
        before = holdout(data, labels)
        labels.update({"0": "risk", "1": "preserved"})
        after = holdout(data, labels)
        for i in ("0", "1"):
            self.assertEqual(before[i], after[i])
        self.assertEqual(features(data[0], FEATURES["D"]),
                         features(dict(data[0], id="changed", label="risk"), FEATURES["D"]))

    def test_matching_is_disjoint(self):
        data = [r for r in archive("data/micro") if r["block"] in BLOCKS]
        pred = [dict(r, pred={}) for r in archive("gold/labels")]
        for m, expected in (("C", 572), ("D", 10)):
            pairs, counts = matched(data, pred, m)
            self.assertEqual(counts["min_errors"], expected)
            self.assertEqual(len({p[k] for p in pairs for k in ("risk", "preserved")}), 2 * expected)
