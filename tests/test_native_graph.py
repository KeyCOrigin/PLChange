import unittest

from plcbench.audit.common import read_rows
from plcbench.native.graph import BASE, first, load_graphs


class NativeGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graphs = load_graphs()

    def test_observed_transitions_are_closed(self):
        self.assertEqual(len(self.graphs), 52)
        for graph in self.graphs.values():
            self.assertIn(graph.initial, graph.moves)
            for s, edges in graph.moves.items():
                self.assertEqual(len(edges), len(graph.alphabet))
                for t, q in edges:
                    self.assertIn(t, graph.moves)
                    self.assertIn(q, (0, 1))
                for t in graph.cuts[s].values():
                    self.assertIn(t, graph.moves)

    def test_counter_reset_clears_memory_even_without_outer(self):
        g = self.graphs["CTU", 0, 5, 0, 0]
        state, _ = g.run([3])
        self.assertEqual(state, (0, 1, 0))
        self.assertEqual(g.migrate(state, "reset_counter"), (0, 0, 0))
        self.assertEqual(len(g.witness(state, (0, 0, 0))), 9)
        outer = self.graphs["CTU", 1, 5, 0, 0]
        self.assertEqual(outer.migrate((1, 1, 1), "reset_counter"), (0, 0, 1))

    def test_first_attempt_is_a_negative_control(self):
        failures = read_rows(BASE.parents[1] / "91-initial/result/failures.jsonl.gz")
        self.assertEqual(len(failures), 516)
        self.assertEqual(sum("gold.closure" in r["errors"] for r in failures), 6)
        self.assertTrue(all(r["policy"] == "reset_counter" for r in failures))

    def test_switch_after_reset_is_not_switch_before_reset(self):
        g = self.graphs["CTU", 1, 10, 0, 0]
        w = (1, 0) * 9 + (1,)
        a = g.trace([1, 3], "drop_outer", w)
        b = g.trace([1], "drop_outer", (3,) + w)
        self.assertEqual(first(a["left"], a["right"]), 19)
        self.assertEqual(first(b["left"], b["right"]), 0)
        with self.assertRaises(ValueError):
            first("00", "0")
