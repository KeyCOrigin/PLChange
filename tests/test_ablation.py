from fractions import Fraction
import unittest

from plcbench.audit.exp83b import BASIC, VARIANTS, encode, ranges, scale
from plcbench.audit.shallow import features, holdout


class FeatureAblations(unittest.TestCase):
    def test_time_units_and_low_bits(self):
        on = dict(block="TON", policy="reset", scan_ms=20, pt_ms=25, prefix=[0, 1, 0])
        self.assertEqual(encode(on, ("ratio", "offset")), (Fraction(3, 2), 1))
        self.assertEqual(scale(dict(on, pt_ms=0)), 1)
        count = dict(block="CTD", policy="cv_only", PV=2, outer=1, prefix=[3, 2])
        self.assertEqual(encode(count, ("previous_bit", "last_bit", "offset")), (1, 0, -2))
        self.assertEqual(encode(dict(count, prefix=[3]), ("previous", "previous_bit")), (-1, -1))
        self.assertEqual(scale(dict(count, PV=0)), 1)
        for row in (on, count):
            for names in BASIC.values():
                self.assertEqual(encode(row, names), features(row, names))

    def test_train_only_bounds_and_invariance(self):
        rows = [dict(block="CTU", policy="drop_outer", outer=1, PV=v, prefix=[1] * v, id=str(v))
                for v in (1, 2, 3, 100)]
        self.assertEqual(ranges(rows)["CTU", "PV=100"], 3)
        self.assertEqual(ranges(rows)["CTU", "PV=3"], 100)
        targets = {r["id"]: "risk" for r in rows}
        targets["100"] = "preserved"
        preds = holdout(rows, targets, VARIANTS, encode=encode)
        self.assertEqual(set(preds["100"].values()), {"risk"})
        self.assertEqual(encode(rows[0], VARIANTS["L"]), encode(dict(rows[0], prefix=[0, 1]), VARIANTS["L"]))
