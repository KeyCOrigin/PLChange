from random import Random
import unittest
from plcbench.verification.gate import select
from plcbench.verification.portfolio import optimize


class Gate(unittest.TestCase):
    def test_fuzz(self):
        rng=Random(214)
        for i in range(36):
            w=2+i%3
            bank={}
            for j in range(3):
                phases=[]
                for h in range(1+(i%2)):
                    row=["0"*16]+["0"*8+format(rng.randrange(1<<w),"x")*8 for _ in range(w)]
                    phases.append([row])
                bank[str(j)]=[dict(cut=8,times=[(10+5*j)*k for k in range(16)]),phases]
            fee=rng.choice([0,20,300,1000])
            r,_=select(bank,w,fee)
            t,_=optimize(bank,w,fee,prune=False)
            for key in ("method","status","price"):
                self.assertEqual(r.get(key),t.get(key))
