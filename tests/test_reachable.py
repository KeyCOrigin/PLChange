import unittest
from itertools import product

from plcbench.networks.chains import extract_plus
from plcbench.networks.reachable import binding, driver, resolve
from plcbench.verification.interval import tick
from plcbench.verification.retest import clocks


class Reachability(unittest.TestCase):
    def test_binding(self):
        source = b"""PROGRAM a
        VAR CONSTANT delay:TIME:=T#3s; END_VAR
        VAR u,v:TON; r:R_TRIG; END_VAR
        r(CLK:=x); u(IN:=r.Q,PT:=delay); v(IN:=u.Q,PT:=delay);
        END_PROGRAM"""
        records,_ = extract_plus(source,"st",annotate=binding)
        m = next(r for r in records if r["lines"] and r["net"]["blocks"][0][0]=="ton")
        self.assertEqual(resolve(m["net"],m["context"])["blocks"][0][1],3000)
        self.assertEqual(m["context"]["ports"][0]["block"],"r_trig")
        self.assertIsNone(driver("r_trig",0,20,(1,1,0)))

    def test_robust_driver(self):
        for kind in ("ton","tof"):
            valid = set()
            for signals in product((0,1),repeat=5):
                paths = set()
                for ts in clocks(list(range(0,15,3))):
                    state,values = None,[]
                    for i,bit in enumerate(signals):
                        state,y = tick(kind.upper(),6,state,bit,ts[i]-ts[i-1] if i else 0)
                        values.append(y)
                    paths.add(tuple(values))
                if len(paths)==1:
                    valid.update(paths)
            for target in product((0,1),repeat=5):
                self.assertEqual(target in valid,driver(kind,6,3,target) is not None)
