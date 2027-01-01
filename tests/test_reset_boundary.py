import unittest
from itertools import product

from plcbench.audit.blocks import Block
from plcbench.audit.exp84c import case, outcomes, replay


class ResetBoundary(unittest.TestCase):
    def test_same_q_different_future_at_switch(self):
        t = case(Block("CTU", pv=3, outer=1), [1, 3], "edge", check_next=True)
        self.assertEqual((t["state"], t["q"], t["earliest"]), ((0, 0, 1), 0, 5))
        self.assertEqual(t["methods"]["cold"], dict(state=(0, 1, 1), q=0, earliest=0,
                                                     scans=1, divergent_inputs=[]))
        self.assertEqual(outcomes(t, "cold")["false_negative"], 1)
        self.assertEqual(t["methods"]["bit"]["earliest"], 5)

    def test_all_short_prefixes(self):
        for name, pv in product(("CTU", "CTD"), (0, 1, 3)):
            block = Block(name, pv=pv, outer=1)
            for n in range(1, 6):
                for prefix in product(range(4), repeat=n):
                    a, q, _ = replay(block, prefix, "full")
                    for mode in ("bit", "extra_scan"):
                        b, actual, cost = replay(block, prefix, mode)
                        self.assertEqual((a, q), (b, actual))
                        self.assertLessEqual(cost, n)

    def test_immediate_vs_delayed(self):
        block = Block("CTD", pv=2, outer=1)
        for prefix in ([1, 2], [3], [1, 0], [1, 3, 0], [1, 3, 1], [1, 3, 2], [1, 3, 3]):
            # If a new reset also occurs, keep the original cut fixed for comparison.
            ref = block.run(prefix)
            truncated = block.run(prefix[1:] if prefix[:2] == [1, 3] else prefix)
            self.assertEqual(ref, truncated)
        with self.assertRaises(ValueError):
            replay(block, [], "bit")
        with self.assertRaises(ValueError):
            replay(Block("CTU", pv=3), [1, 3], "bit")
