import unittest
from plcbench.audit.exp269 import fit


class Calibration(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(fit([(-1,-3),(-2,-4)]),-3)
        self.assertEqual(fit([(1,1)]),0)
        self.assertRaises(ValueError,fit,[])
