import unittest
from plcbench.verification.heartbeat import decide


class Dispatch(unittest.TestCase):
    def test_replay(self):
        self.assertEqual(decide([])["action"]["period_ms"], 7)
        self.assertEqual([decide([x])["action"]["period_ms"]
                          for x in ("00000000", "00000004", "00000044")], [20, 14, 7])
        self.assertEqual(decide(["00000000", "04440000"])["stage"], 0)
        self.assertEqual(decide(["00044444", "00000000"])["stage"], 1)
        self.assertEqual(decide(["00000000", "00000000"])["stage"], 2)
        self.assertEqual(decide(["77777777"])["status"], "inconsistent")
        self.assertRaises(ValueError, decide, ["80"])
