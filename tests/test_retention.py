import unittest
from plcbench.retention import extract,select
from plcbench.networks.timeline import run


class Retention(unittest.TestCase):
    def candidates(self,body,**kwargs):
        code=("FUNCTION_BLOCK FB_Test VAR_INPUT x:BOOL; END_VAR VAR a,b:TON; END_VAR "+
              body+" END_FUNCTION_BLOCK").encode()
        return [r for r in extract({"main.st":code},**kwargs) if r["status"]=="eligible"]

    def test_parallel(self):
        rows=self.candidates("a(x,T#10ms);b(x,T#30ms);")
        t,=[s for s in rows if s["cohort"]=="parallel"]
        self.assertFalse(self.candidates("a(x,T#10ms);b(x,T#30ms);",syntax=False))
        values=run(t["model"],dict(times=[0,10,20,30],signals=[1]*4,cut=2))
        self.assertEqual([v&3 for v in values],[0,1,1,3])
        self.assertEqual([r["selection"] for r in select([dict(t,repo="a")]*2)],["selected","duplicate"])
        self.assertEqual(next(select([dict(t,repo="a")],{t["key"]}))["selection"],"prior")

    def test_persistent_command(self):
        rows=self.candidates("a.in:=x;a.pt:=T#10ms;a();b(a.q,T#10ms);")
        t,=[s for s in rows if s["cohort"]=="blocks"]
        self.assertEqual(len(t["pins"]),2)
        self.assertFalse(any(r["cohort"]=="parallel" for r in rows))
        self.assertEqual([v&3 for v in run(t["model"],dict(times=[0,10,20,30],signals=[1]*4,cut=2))],[0,1,3,3])

    def test_no_unbound_pair(self):
        self.assertFalse(any(r["cohort"]=="parallel" for r in self.candidates("a(x,T#1s);b(unknown,T#1s);")))
