import unittest

from plcbench.networks.station import reference,render
from plcbench.networks.native import program


class StationTests(unittest.TestCase):
    def test_scan_order(self):
        pt=[300000,5000,1000]
        times=[i*500 for i in range(16)]
        self.assertEqual(reference(times,[3]*16,pt),("0022222222222444",[[12,1],[15,2]]))
        self.assertEqual(reference(times,[3]*16,pt,1)[0],"00"+"2"*14)

    def test_arrival_overrides_timeout(self):
        t=[i*50000 for i in range(16)]
        pt=[300000,5000,1000]
        self.assertEqual(reference(t,[1]*16,pt)[0][7],"9")
        self.assertEqual(reference(t,[1]*7+[3]*9,pt)[0][7],"0")

    def test_closed_emitter(self):
        net=dict(ports=3,blocks=[["ton",50,["literal",0]]]*3)
        for op in (["case","x"],["invoke",0,-1],["foreign"]):
            with self.assertRaises(ValueError):
                render(dict(types=["bool"],inputs=[],nodes=[op]),net,*program(net,0))
