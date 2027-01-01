import unittest
from plcbench.native.graph import load_graphs
from plcbench.verification.uncertain import ObservationIndex
from plcbench.verification.sensors import query, recommend


class SensorChoice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i = ObservationIndex(load_graphs()["CTU", 1, 10, 0, 0])

    def test_same_output_different_preferred_field(self):
        i = self.i
        states = i.observe([1], "0")
        self.assertEqual(recommend(i, states, "drop_outer")["minimal"], [("m",)])
        self.assertEqual(recommend(i, states, "reset_counter")["minimal"], [("zero",)])
        self.assertEqual(query(i, states, "drop_outer", "m", 0), "risk")
        self.assertEqual(query(i, states, "drop_outer", "m", 1), "preserved")
        self.assertEqual(query(i, states, "drop_outer", "h", 1), "unknown")
        self.assertEqual(query(i, states, "drop_outer", "h", 0), "inconsistent")

    def test_exhaust_budget_and_empty_read(self):
        i = self.i
        states = i.observe([1])
        self.assertEqual(recommend(i, states, "drop_outer")["minimal"], [("at_pv", "m")])
        self.assertEqual(recommend(i, states, "drop_outer", ("m",))["minimal"], [])
        self.assertEqual(recommend(i, states, "full")["minimal"], [()])
        with self.assertRaises(ValueError):
            recommend(i, {}, "drop_outer")
