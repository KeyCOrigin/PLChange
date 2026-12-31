from itertools import product
import unittest

from plcbench.verification.timing import CODES, expected, timeline, verify


class SwitchObserverTests(unittest.TestCase):
    def test_retained_history(self):
        self.assertTrue(verify("S210", "S211", cold=True)["ok"])
        self.assertFalse(verify("S210", "S211")["ok"])
        self.assertEqual(timeline("E211", "1|101"), [0, 0, 0, 1])
        self.assertEqual(timeline("R210", "11|10"), [0, 1, 0, 0])

    def test_one_field_perturbations(self):
        variants = [(a, b) for a, b in product(CODES, repeat=2)
                    if sum(x != y for x, y in zip(a, b)) == 1]
        self.assertEqual(len(variants), 216)
        self.assertEqual(sum(verify(a, b, cold=True)["ok"] for a, b in variants), 36)
        for a, b in variants:
            failure = verify(a, b)
            self.assertFalse(failure["ok"])
            for code, field in ((a, "got"), (b, "want")):
                word = failure["trace"]
                self.assertEqual(timeline(code, word)[-1], failure[field])
                self.assertEqual(expected(code, word), failure[field])

    def test_unsupported_target(self):
        with self.assertRaises(ValueError):
            verify("R211", "R400")
