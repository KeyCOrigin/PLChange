import unittest
from plcbench.audit.exp107 import separate, pack


class Readings(unittest.TestCase):
    def test_hamming(self):
        for distance in range(5):
            s = separate({0: "a"}, {2**distance-1: "b"})
            self.assertEqual(s["distance"], distance)
            self.assertEqual(s["checks"]["one_error"], distance >= 3)
            self.assertEqual(s["shared_with_one_error"] is None, distance >= 3)

    def test_two_bits_no_single(self):
        answer = separate({0: "a", 5: "b"}, {1: "c", 4: "d"})
        self.assertFalse(answer["checks"]["one_up"])
        self.assertTrue(answer["checks"]["both"])
        self.assertEqual(pack("12000000"), 9)
        with self.assertRaises(ValueError):
            pack("80000000")
