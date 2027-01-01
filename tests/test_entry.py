import unittest
from plcbench.entry import extract


class Entry(unittest.TestCase):
    def test_alias(self):
        root=b"""FUNCTION_BLOCK B VAR_IN_OUT x:BOOL; END_VAR VAR t:TON; END_VAR
        t(IN:=true,PT:=t#1s);x:=t.Q;END_FUNCTION_BLOCK
PROGRAM p VAR f:B; z:BOOL; a:TON; END_VAR f(x:=z);a(in:=z,pt:=t#2s);END_PROGRAM"""
        fs={"f.st":root,"a.tctto":b'<Task Name="T"><CycleTime>5000</CycleTime><Priority>1</Priority><PouCall><Name>P</Name></PouCall></Task>'}
        r,=[t for t in extract(fs) if t.get("cohort")=="blocks"]
        self.assertEqual(r["targets"],["f.t.q","a.q"])
        self.assertNotIn("f.x",r["fields"])
        fs["f.st"]=root.replace(b"f(x:=z);",b"f(x:=z); f(x:=z);")
        self.assertIn("non_unique_alias",[t["status"] for t in extract(fs)])
