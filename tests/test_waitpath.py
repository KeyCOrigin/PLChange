import unittest
from plcbench.networks.heartbeat import simulate, start_for


class WaitPath(unittest.TestCase):
    def test_delay(self):
        words = [3]*16
        trace, inputs = simulate(words, list(range(16)), 2, None, "closed")
        self.assertEqual(trace[:6], "100440")
        self.assertEqual(inputs, [1]+[3]*4+[1]*11)
        self.assertIsNone(start_for(words))
        self.assertEqual(simulate(start_for(inputs), list(range(16)), 2, None, "closed")[1], inputs)

    def test_no_spurious_start(self):
        words = [0, 1]*8
        self.assertEqual(simulate(words, list(range(16)), 20, 1, "closed")[1], words)
        with self.assertRaises(ValueError):
            simulate(words, list(range(16)), 2, None, "other")
