import unittest

from plcbench.audit.blocks import Block, solve
from plcbench.audit.exp83b import encode
from plcbench.audit.exp84a import SPECS
from plcbench.audit.order import PV, generate, last_epoch, segment, signature, window_predictions
from plcbench.audit.common import archive


class MatchedOrder(unittest.TestCase):
    def test_inputs_are_unique_matched_and_external(self):
        self.assertTrue(set(PV).isdisjoint(r.get("PV") for r in archive("data/micro")))
        seen = set()
        for pair, (a, b) in generate():
            self.assertEqual(signature(a["prefix"]), signature(b["prefix"]))
            self.assertEqual(a["prefix"][-pair["tail"]:], b["prefix"][-pair["tail"]:])
            for cols in SPECS.values():
                self.assertEqual(encode(a, cols), encode(b, cols))
            for row in (a, b):
                key = row["block"], row["PV"], tuple(row["prefix"])
                self.assertNotIn(key, seen)
                seen.add(key)
                _, direct, _ = last_epoch(row)
                self.assertEqual(direct, Block.from_row(row).run(row["prefix"]))
        self.assertEqual(len(seen), 1536)

    def test_controls_and_counterfactual(self):
        examples = {}
        for pair, rows in generate():
            examples.setdefault((pair["kind"], pair["block"]), rows)
            if len(examples) == 6:
                break
        for (kind, block), rows in examples.items():
            alarms = []
            for row in rows:
                pred, q, expected, size = window_predictions(row)
                self.assertEqual(pred["since_reset"], solve(row)["label"])
                self.assertEqual(q["since_reset"], expected)
                self.assertLess(size, len(row["prefix"]))
                alarms.append(pred["full"] == "risk")
            self.assertEqual(sum(alarms), {"both_preserved": 0, "opposite": 1, "both_risk": 2}[kind])

    def test_no_silent_generalization_of_low_reset(self):
        with self.assertRaises(ValueError):
            last_epoch(dict(prefix=[2, 1, 3], PV=4, block="CTU"))
        with self.assertRaises(ValueError):
            segment(2, 3)
