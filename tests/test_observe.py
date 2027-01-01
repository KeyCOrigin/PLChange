import unittest

from plcbench.verification.observe import inspect


class LogAPI(unittest.TestCase):
    def setUp(self):
        self.base = dict(block="CTU", PV=10, outer=1, policy="drop_outer", prefix=[1], q="0")

    def test_observation_and_witness(self):
        info = inspect(self.base)
        self.assertEqual(info["answer"], "unknown")
        self.assertEqual(info["trusted_options"], [("m",)])
        self.assertEqual(len(info["examples"]["risk"]["witness"]), 17)
        self.assertEqual(inspect(dict(self.base, reads=[["m", 0]]))["answer"], "risk")
        self.assertEqual(inspect(dict(self.base, reads=[["m", 1]]))["answer"], "preserved")

    def test_erroneous_observations(self):
        def read(values, budget):
            return inspect(dict(self.base, reads=[["m", v] for v in values], max_faults=budget))
        self.assertEqual(read([1, 0], 0)["reason"], "sensor_conflict")
        self.assertEqual(read([1, 0], 1)["answer"], "unknown")
        self.assertEqual(read([1, 1, 0], 1)["answer"], "preserved")
        self.assertEqual(read([0, 1, 0], 1)["answer"], "risk")
        self.assertEqual(inspect(dict(self.base, prefix=[2], q="1"))["reason"], "impossible_output_log")

    def test_explicit_clock_contract(self):
        row = dict(block="TOF", prefix=[1, 0, 0], policy="reset", pt_ms=20, scan_ms=20)
        self.assertEqual(inspect(row)["reason"], "fixed_period_required")
        row.update(fixed_period=True)
        self.assertEqual(inspect(dict(row, times_ms=[0, 20, 39]))["reason"], "nonuniform_clock")
        self.assertEqual(inspect(dict(row, times_ms=[0, 20, 40]))["answer"], "preserved")

    def test_malformed_and_unknown_inputs(self):
        for bad in (dict(prefix=[]), dict(q="10"), dict(reads=[["m", 2]]), dict(prefix=[4]),
                    dict(max_faults=-1), dict(times_ms=[]), dict(pv=10), dict(outer=False)):
            with self.assertRaises(ValueError):
                inspect({**self.base, **bad})
        self.assertEqual(inspect(dict(self.base, PV=99))["answer"], "unsupported")
        self.assertEqual(inspect(dict(self.base, policy="no-such-policy"))["answer"], "unsupported")
