import unittest
from random import Random

from plcbench.verification.acquire import minimum_bits, requirements, fields, verify_bits


class Acquire(unittest.TestCase):
    def test_cover(self):
        rng = Random(115)
        for _ in range(180):
            rules = tuple((rng.randrange(1, 256), rng.randrange(1, 4)) for _ in range(5))
            opt = min((m.bit_count() for m in range(256) if all((m & k).bit_count() >= n for k, n in rules)),
                      default=None)
            chosen = minimum_bits(rules)
            self.assertEqual(opt, chosen.bit_count() if chosen is not None else None)

    def test_distance(self):
        self.assertIsNone(requirements([{1, 2}]))
        self.assertEqual(requirements([{7}]), ())
        self.assertEqual(fields(257), ["q0@8", "q1@8"])
        traces = [["0"*16, "0"*16, "0"*8+"32"+"0"*6]]
        self.assertTrue(verify_bits(traces, 2, 1))
        self.assertFalse(verify_bits(traces, 2, 2))
