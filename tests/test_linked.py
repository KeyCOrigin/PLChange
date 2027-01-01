import unittest
from plcbench.networks.linked import enumeration,members,resolve


class Linking(unittest.TestCase):
    def test_external_enum(self):
        text=b"<DUT><Declaration>TYPE E : (a,b:=7,c) INT; END_TYPE</Declaration></DUT>"
        self.assertEqual(enumeration(text),("e",dict(a=0,b=7,c=8)))
        for bad in [b"0",b"aa",b"70000"]:
            with self.assertRaises(ValueError):
                enumeration(text.replace(b"7",bad))

    def test_project_bounded(self):
        raw=b'<P><Compile Include="FB\\a.TcPOU"/><Compile Include="../b.TcPOU"/></P>'
        self.assertEqual(members("a/x.plcproj",raw),{"a/FB/a.TcPOU"})
        with self.assertRaises(ValueError):
            members("p",b"<!DOCTYPE p><p/>")

    def test_global_stays_initial(self):
        g={"GlobalVars":b"VAR_GLOBAL enabled:BOOL:=TRUE; END_VAR"}
        src=b"""PROGRAM main
VAR a,b:TON; END_VAR
a(IN:=globalvars.enabled,PT:=T#3ms); b(IN:=a.Q,PT:=T#2ms); END_PROGRAM"""
        t,=resolve({"a.st":src},g)["cases"]
        self.assertEqual(t["inputs"],[])
        self.assertEqual(t["model"]["first"],[1])
        with self.assertRaises(ValueError):
            resolve({"a.st":src,"b.st":src},g)

    def test_conflicting_preset(self):
        child=b"""FUNCTION_BLOCK gate
VAR_INPUT delay:TIME; END_VAR VAR a,b:TON; END_VAR
a(IN:=TRUE,PT:=delay); b(IN:=a.Q,PT:=T#1s); END_FUNCTION_BLOCK"""
        root=b"PROGRAM main\nVAR one,two:gate; END_VAR one(delay:=T#1s); two(delay:=T#2s);"
        r=resolve({"a.st":root,"b.st":child},{})
        self.assertFalse([t for t in r["cases"] if t["unit"]=="gate"])
        self.assertFalse(r["bindings"])
