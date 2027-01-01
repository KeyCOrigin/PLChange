import unittest

from plcbench.verification.repeats import shortest, compare, decode


class Repeats(unittest.TestCase):
    def test_mixed(self):
        tests = {"first": (3, 0, 3), "second": (0, 3, 1)}
        self.assertEqual(shortest(tests), ["first", "second"])
        self.assertIsNone(shortest({"constant": (0,)}))
        self.assertEqual(len(shortest({"a": (1,)})), 3)
        self.assertIsNone(shortest(compare({"a": (1,)})))

    def test_global(self):
        t = {"a": [{0}, {1}]}
        self.assertEqual(decode(["a"]*3, t, [1, 0, 0]), [0])
        self.assertEqual(decode(["a"]*3, t, [1, 0, 0], 2), [0, 1])
        self.assertRaises(ValueError, decode, ["a"], t, [256])
