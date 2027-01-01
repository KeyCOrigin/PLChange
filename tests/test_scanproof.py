import unittest
from plcbench.networks.scanproof import clears


class Clears(unittest.TestCase):
    def test_only_sufficient(self):
        call=["call",0,["const",0,"bool"],["const",1,"time"]]
        m=dict(ports=[],ops=[call],stages=["ton"])
        self.assertTrue(clears(m))
        self.assertFalse(clears(dict(m,stages=["tp"])))
        self.assertFalse(clears(dict(m,ops=[call[:3]+[["const",0,"time"]]])))
        self.assertFalse(clears(dict(m,ops=[["if",[[["const",1,"bool"],[call]]],[]]])))
        self.assertFalse(clears(dict(m,ops=[["call",0,["const",1,"bool"],None],call])))
