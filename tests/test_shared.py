import unittest
from plcbench.networks.site import extract

GV=b"VAR_GLOBAL x AT %I*:BOOL; flag:BOOL; END_VAR"
BODY=b"PROGRAM Main VAR a,b:TON; END_VAR a(IN:=g.x,PT:=T#1s);g.flag:=a.q;b(IN:=g.flag,PT:=T#5s); END_PROGRAM"


class Storage(unittest.TestCase):
    def test_global(self):
        def case(code=BODY,gv=GV):
            return extract({"g.gvl":gv,"m.st":code})
        t,=case()["cases"]
        self.assertEqual(t["inputs"],["$g.x"])
        self.assertIn("$g.flag",t["fields"])
        self.assertFalse(case(BODY+b"\nPROGRAM Other VAR j:int;END_VAR g.flag:=TRUE; END_PROGRAM")["cases"])
        self.assertTrue(case(BODY,GV.replace(b"AT %I*",b""))["conditional"])
        self.assertTrue(case(BODY,GV.replace(b"%I*",b"%M*"))["rejected"])
        self.assertFalse(case(BODY+b"\nPROGRAM Other VAR j:int;END_VAR j:=ADR(g.flag); END_PROGRAM")["cases"])

    def test_nested_and_external(self):
        fs={"g.gvl":b"VAR_GLOBAL x AT %I*:BOOL; status:Rec; END_VAR",
            "main.st":b"TYPE Rec : STRUCT flag:BOOL; END_STRUCT END_TYPE\n"
            b"FUNCTION_BLOCK Child VAR a:TON; END_VAR VAR_EXTERNAL status:Rec; END_VAR "
            b"a(IN:=g.x,PT:=T#1s);status.flag:=a.q; END_FUNCTION_BLOCK\n"
            b"PROGRAM Main VAR b:TON;c:Child; END_VAR c();b(IN:=g.status.flag,PT:=T#1s); END_PROGRAM"}
        r=extract(fs)
        self.assertEqual(r["cases"][0]["targets"],["c.a.q","b.q"])
        self.assertFalse(extract(fs,records=False)["cases"])
        fs["main.st"]=fs["main.st"].replace(b"c();",b"c();g.status:=foo;")
        self.assertFalse(extract(fs)["cases"])
