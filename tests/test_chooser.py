import unittest
from plcbench.chooser import choose,prepared
from plcbench.verification.priced import catalogue
from plcbench.verification.portfolio import optimize


class Reuse(unittest.TestCase):
    def test_mask(self):
        for w in (2,3,4):
            b={str(i):[{"times":list(range(16))},[[["0"*16]+[format(j,"x")*16 for j in range(w)]]]*2] for i in range(3)}
            self.assertEqual(prepared(b,w),catalogue(b,w))
            ref=optimize(b,w,prune=False)[0]
            r=choose(b,w)[0]
            self.assertEqual(r["status"],ref["status"])
            self.assertEqual(r.get("price"),ref.get("price"))

    def test_empty(self):
        with self.assertRaises(ValueError):
            choose({},3)
