from copy import deepcopy
import unittest
from plcbench.interleave import prepare,plan,replay


class Interleave(unittest.TestCase):
    def test_alias(self):
        # Phase swaps A/B but not C. One phase lie requires up to three readings.
        table={"p":[{0},{1},{2},{1},{0},{2}]}
        costs={"p":(1,0,0)}
        a,p,_=prepare(table,costs)
        for n in (0,1):
            t=plan(a,p,17,n)
            self.assertEqual(t["bound"],(1000+17*(2*n+1),2*n+1,1))
            replay(table,costs,17,n,t)
            bad=deepcopy(t)
            bad["tree"]["branches"].popitem()
            self.assertRaises(ValueError,replay,table,costs,17,n,bad)

    def test_interaction(self):
        # A phase read is useful only for the inexpensive branch of the first disambiguation.
        table={"p":[{0},{1},{1},{1},{0},{1}],"q":[{0},{0},{1},{2},{0},{1}]}
        costs={"p":(1,0,0),"q":(1,0,200)}
        a,p,_=prepare(table,costs)
        t=plan(a,p,10,1)
        replay(table,costs,10,1,t)
        self.assertEqual(t["bound"],(2200,3,2))
        self.assertEqual(t["tree"]["action"],"p")
        self.assertEqual({r["action"] for r in t["tree"]["branches"].values()},{"q","phase"})

    def test_failure(self):
        table={"p":[{1}]*6}
        costs={"p":(1,0,0)}
        a,p,_=prepare(table,costs)
        t=plan(a,p,20,1)
        self.assertEqual(replay(table,costs,20,1,t)["collision"],[0,1])
