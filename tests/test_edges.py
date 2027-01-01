import unittest
from itertools import product

from plcbench.audit.blocks import Block
from plcbench.audit.exp84a import GRID, edge_rule, exhaustive, reachable


class EdgeMemory(unittest.TestCase):
    def test_grid_covers_state_space_and_all_four_signals(self):
        n = 0
        for name, pv in product(("CTU", "CTD"), GRID):
            block = Block(name, pv=pv, outer=1)
            reached = dict(reachable(block))
            self.assertEqual(set(reached),
                             {(i, m, h) for i in range(pv + 1) for m, h in ((0, 0), (0, 1), (1, 1))})
            for state, prefix in reached.items():
                self.assertTrue(prefix)
                self.assertEqual(block.run(prefix), state)
                for signal in range(4):
                    next_state, _ = block.step(state, signal)
                    self.assertIn(next_state, reached)
                    if signal >= 2:
                        self.assertEqual(next_state[0], 0 if name == "CTU" else pv)
            n += len(reached)
        self.assertEqual(n, 9036)

    def test_minimality_and_gate_ablations(self):
        cases = list(exhaustive((0, 1, 2, 3, 7, 10)))
        for r in cases:
            self.assertEqual(r["pred"]["rule"], r["label"])
            self.assertEqual(r["predicted_first"], r["earliest"])
            self.assertEqual(r["replayed"], r["earliest"])
        for gate in ("inner", "outer", "distance"):
            self.assertTrue(any(r["label"] != r["pred"]["omit_" + gate] for r in cases))

    def test_longest_delay_and_scope(self):
        for name, cv in (("CTU", 0), ("CTD", 255)):
            block = Block(name, pv=255, outer=1)
            a = (cv, 0, 1)
            b = block.migrate(a, "drop_outer")
            self.assertEqual(block.replay(a, b, [1, 0] * 254 + [1]), 509)
            self.assertEqual(edge_rule(block, a)[1], 509)
        with self.assertRaises(ValueError):
            edge_rule(Block("CTD", pv=5, outer=0), (5, 0, 1))
