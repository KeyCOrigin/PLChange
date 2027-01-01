import unittest

from plcbench.audit.blocks import Block
from plcbench.audit.exp86 import crosscheck
from plcbench.verification.state import StateAnalysis, projections


class StateAnalysisTests(unittest.TestCase):
    def test_minima_do_not_assume_independent_fields(self):
        masks, bad = projections(("X", "Y"), {(0, 0): 0, (1, 1): 1})
        self.assertEqual(masks, [("X",), ("Y",)])
        self.assertEqual(len(bad), 1)
        self.assertEqual(projections(("X",), {(1,): 0, (2,): 0})[0], [()])

    def test_switch_reveals_hidden_bit(self):
        for name in ("CTU", "CTD"):
            m = StateAnalysis(Block(name, pv=4, outer=1), ("CV", "m", "h"), ("drop_outer",))
            self.assertEqual(m.analyze("current")["minimal"], [("CV",)])
            self.assertEqual(m.analyze("future")["minimal"], [("CV", "h")])
            self.assertEqual(m.analyze("paired", "drop_outer")["minimal"], [("CV", "m", "h")])
            self.assertGreater(crosscheck(m), 0)
            self.assertGreater(len(m.full), len(m.histories))
            with self.assertRaises(ValueError):
                m.analyze("paired", "reset")

    def test_cutting_at_different_times(self):
        m = StateAnalysis(Block("CTU", pv=100, outer=1), ("CV", "m", "h"), ("drop_outer",))
        self.assertEqual(m.analyze("paired", "drop_outer", (2,))["minimal"], [()])
        self.assertEqual(m.analyze("future", known=(3,))["minimal"], [()])
        self.assertEqual(m.analyze("paired", "drop_outer", (3,))["minimal"], [("h",)])
        for x in range(4):
            self.assertEqual(m.analyze("paired", "drop_outer", (3, x))["minimal"], [()])
        full = m.analyze("paired", "drop_outer")
        short = m.analyze("paired", "drop_outer", single=True)
        self.assertEqual((full["classes"], short["classes"]), (301, 4))
        self.assertEqual(full["minimal"], short["minimal"])

    def test_non_counter_machines(self):
        for k in ("RS", "SR"):
            model = StateAnalysis(Block(k), ("Q", "x", "y"), ("reset",))
            self.assertEqual(model.analyze("future")["minimal"], [("Q",)])
        for k in ("TON", "TOF"):
            model = StateAnalysis(Block(k, pt_ms=50, scan_ms=10), ("ticks",), ("reset",))
            self.assertGreater(crosscheck(model), 0)
            self.assertEqual(model.analyze("paired", "reset")["minimal"], [("ticks",)])
