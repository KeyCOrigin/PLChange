import unittest
from plcbench.networks.trials import actions
from plcbench.verification.retest import clocks


class Trials(unittest.TestCase):
    def test_caps(self):
        for n in (0,1,5,10):
            m=dict(ports=list(range(n)),ops=[],types=["time"]*3,first=[0,1,86400000])
            jobs=list(actions(m))
            self.assertTrue(1<=len(jobs)<=48)
            for j in jobs:
                self.assertLess(max(j["signals"]),1<<n)
                self.assertLess(max(j["times"]),2**31-1)
                self.assertEqual(len(list(clocks(j["times"]))),31)
