import unittest
from plcbench.verification.portfolio import optimize,decide


def sample(mode):
    # Two phases swap all response labels. No test without context can identify the site.
    a=["0"*16,"0"*16,"2"*16]
    b=[a[0],a[2],a[1]]
    g=[[[*a]],[[*b]]] if mode=="stable" else [[a,b]]
    return {"x":[dict(cut=8,times=list(range(16))),g]}


class Portfolio(unittest.TestCase):
    def test_phase(self):
        bank=sample("stable")
        t,p=optimize(bank,2)
        self.assertEqual(t["method"],"observe")
        self.assertEqual(t["price"],1035)
        self.assertEqual(decide(p,quality="one_flip")["price"],1075)
        self.assertEqual(optimize(bank,2,quality="unverified")[0]["status"],"unresolved")
        self.assertEqual(optimize(sample("vary"),2)[0]["status"],"unresolved")

    def test_budget(self):
        bank=sample("stable")
        bank["x"][1][1]=bank["x"][1][0]
        t,p=optimize(bank,2)
        self.assertEqual(t["method"],"fixed")
        self.assertEqual(t["price"],1015)
        self.assertFalse("seen" in p)
        with self.assertRaises(ValueError):
            decide(p,0)
        self.assertEqual(t["price"],optimize(bank,2,prune=False)[0]["price"])
