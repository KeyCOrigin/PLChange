import unittest

from plcbench.networks.capfeed import circuit
from plcbench.networks.study import simulate
from plcbench.verification.strategy import encode_options


class Feed(unittest.TestCase):
    def test_gating(self):
        times = [i*1000 for i in range(16)]
        self.assertEqual(simulate(circuit(),dict(signals=[1]*16,times=times,cut=8)),"0"*16)
        self.assertTrue(simulate(circuit(),dict(signals=[3]*16,times=times,cut=8)).endswith("b"))
        self.assertNotEqual(simulate(circuit("loose"),dict(signals=[1]*16,times=times,cut=8)),"0"*16)

    def test_hex_output(self):
        words=encode_options([["0"*16]+[s*16 for s in "02ab"]],4,0)
        self.assertIn(255,words[2])
        self.assertNotIn(255,words[1])
