from itertools import product
import unittest

from plcbench.native.graph import load_graphs
from plcbench.verification.uncertain import ObservationIndex


class UnknownStarts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graphs = load_graphs()

    def test_same_q_and_count_opposite_answers(self):
        i = ObservationIndex(self.graphs["CTU", 1, 10, 0, 0])
        states = i.observe([1], "0")
        self.assertEqual(i.decide(states, "drop_outer", {0: 1})["answer"], "unknown")
        self.assertEqual(i.decide(states, "drop_outer", {1: 1})["answer"], "preserved")
        self.assertEqual(i.decide(states, "drop_outer", {1: 0})["answer"], "risk")
        self.assertEqual(i.decide(states, "drop_outer", {0: 10})["answer"], "inconsistent")

    def test_inconsistent_and_malformed(self):
        i = ObservationIndex(self.graphs["CTU", 1, 10, 0, 0])
        self.assertEqual(i.decide(i.observe([2], "1"), "drop_outer")["answer"], "inconsistent")
        for word, outputs in (([4], "1"), ([1], "00"), ([0], "x")):
            with self.assertRaises(ValueError):
                i.observe(word, outputs)

    def test_decision_can_be_unique_when_future_is_not(self):
        i = ObservationIndex(self.graphs["CTU", 1, 5, 0, 0])
        v = i.decide(i.observe([0]), "full")
        self.assertGreater(v["behaviors"], 1)
        self.assertEqual(v["answer"], "preserved")

    def test_all_short_filtered_words_match_individual_replays(self):
        for cfg in (("CTU", 1, 2, 0, 0), ("TOF", 0, 0, 25, 20), ("RS", 0, 0, 0, 0)):
            g = self.graphs[cfg]
            i = ObservationIndex(g)
            for word in product(g.alphabet, repeat=2):
                for output in product("01?", repeat=2):
                    ends = {end for s in i.paths for end, q in [g.run(word, s)]
                            if all(x in ("?", y) for x, y in zip(output, q))}
                    self.assertEqual(set(i.observe(word, output)), ends)
