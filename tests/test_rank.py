import unittest
from plcbench.probes.retest_rank import prompt, shortlist


class Shortlist(unittest.TestCase):
    def test_physical(self):
        net = dict(ports=1, blocks=[["ton", 7, ["port", 0]], ["tof", 200, ["q", 0]]])
        chosen = shortlist(net)
        self.assertEqual(len({tuple(j["signals"]) for j in chosen}), 4)
        self.assertEqual(chosen[0]["signals"], [1]*16)
        self.assertTrue(all(j["times"][1]==67 for j in chosen))
        self.assertNotIn("probe", prompt(net, chosen))
        net["ports"] = 0
        self.assertLess(len(shortlist(net)), 4)
