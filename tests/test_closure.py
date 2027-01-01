import unittest
from plcbench.audit.exp94 import closure
from plcbench.native.graph import load_graphs
from plcbench.verification.uncertain import ObservationIndex


class BeliefClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graphs = load_graphs()

    def test_same_answer_different_timer_states(self):
        i = ObservationIndex(self.graphs["TOF", 0, 0, 25, 20])
        result = closure(i)
        item = result["examples"]["last_only_states"]
        x, q = item["prefix"], item["q"]
        a, b = i.observe(x, q), i.observe(x, "?"*(len(q)-1)+q[-1])
        self.assertTrue(a.keys() < b.keys())
        self.assertIn(item["extra"], b.keys() - a.keys())
        self.assertEqual(i.decide(a, "reset")["answer"], i.decide(b, "reset")["answer"])

    def test_stale_can_obscure_a_counter_decision(self):
        i = ObservationIndex(self.graphs["CTU", 1, 5, 0, 0])
        r = closure(i)
        self.assertGreater(r["counts"]["stale_decision"], 0)
        self.assertNotIn("last_decision", r["counts"])
        with self.assertRaises(ValueError):
            closure(i, limit=1)
