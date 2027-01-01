import unittest
from plcbench.verification.handover import analyze


class Handover(unittest.TestCase):
    times = list(range(0, 320, 20))
    example = dict(key="0b0e831bb7a881af132f", signals=[0]+[1]*10+[0]*5, cut=8, position=1,
                   times=[times, [0, 21]+times[2:]])

    def test_observation(self):
        out = analyze(self.example)
        self.assertEqual(out["status"], "unresolved")
        self.assertIn("q0@7", out["single_readings"])
        self.assertNotIn("first", out["single_readings"])
        self.assertEqual(analyze(dict(self.example, observed={"q0@7": 0}))["stages"], [0])
        self.assertEqual(analyze(dict(self.example, observed={"time_ms": 20}))["stages"], [1])
        self.assertEqual(analyze(dict(self.example, observed={"first": 2}))["status"], "inconsistent")

    def test_error_bound(self):
        data = dict(record=self.example, error_ms=1, observed={"time_ms": 20})
        out = analyze(data)
        self.assertEqual(out["status"], "unresolved")
        self.assertNotIn("time_ms", out["single_readings"])

    def test_malformed(self):
        for change in (dict(position=2), dict(cut=17), dict(observed={"q2@7": 1}), dict(error_ms=-1),
                       dict(signals=[2]*16), dict(typo=1)):
            with self.assertRaises(ValueError):
                analyze(dict(self.example, **change))
