import unittest
from plcbench.networks.callgraph import Project
from plcbench.networks.projection import extract

CHILD=b"""FUNCTION_BLOCK delay
VAR_INPUT x:BOOL; d:TIME; END_VAR VAR_OUTPUT ready:BOOL; END_VAR VAR stage:TON; END_VAR
stage(IN:=x,PT:=d); ready:=stage.Q;
END_FUNCTION_BLOCK"""
MAIN=b"""PROGRAM root
VAR a,b:delay; flag:BOOL; step:INT; END_VAR
VAR_INPUT run:BOOL; END_VAR
a(x:=run,d:=T#3ms,ready=>flag);
CASE step OF
0: IF flag THEN step:=1; END_IF;
1: b(x:=flag,d:=T#7ms); IF b.ready THEN step:=0; END_IF;
END_CASE; END_PROGRAM"""


def source(code=MAIN):
    return extract(Project({"a.st":CHILD,"p.st":code}))


class Cones(unittest.TestCase):
    def test_link(self):
        t,=source()["cases"]
        self.assertTrue(t["cross_file"])
        self.assertEqual(t["targets"],["a.stage.q","b.stage.q"])
        self.assertEqual(t["inputs"],["run"])
        self.assertIn("step",t["carried"])

    def test_disconnected(self):
        for s in (b"b(x:=run,d:=T#7ms);",b"b(x:=a.ready,d:=T#7ms);"):
            items=source(MAIN.split(b"CASE")[0]+s)["cases"]
            self.assertEqual(len(items),int(b"a.ready" in s))

    def test_opaque_affecting_expression(self):
        self.assertFalse(source(MAIN.replace(b"IF flag",b"IF mystery(flag)"))["cases"])
        self.assertFalse(source(MAIN.replace(b"ready=>flag",b"bad=>flag"))["cases"])
        self.assertFalse(source(MAIN.replace(b"b(x:=flag",b"b(x:=bad"))["cases"])

    def test_no_register_by_shared_input(self):
        code=b"PROGRAM main\nVAR t:TON; l:BOOL; END_VAR l:=TRUE; t(IN:=l,PT:=T#3s); l:=t.Q;"
        self.assertFalse(source(code)["cases"])
