import unittest

from plcbench.networks.callgraph import Project,arguments,literal

FB=b"""FUNCTION_BLOCK Cell
VAR_INPUT delay: TIME; END_VAR
VAR tm: TON; END_VAR
tm(IN:=ok,PT:=delay);
END_FUNCTION_BLOCK"""
MAIN=b"""PROGRAM Main
VAR a,b:Cell; END_VAR
a(delay:=T#10ms); b(delay:=T#2s);
END_PROGRAM"""


class BindingTests(unittest.TestCase):
    def test_scope(self):
        files={"Main.st":MAIN,"cell.st":FB}
        self.assertEqual([t["ms"] for t in Project(files).timers()],[10,2000])
        files["other.st"]=FB
        self.assertTrue(all(t["status"]=="ambiguous_unit" for t in Project(files).timers()))

    def test_dynamic(self):
        src=MAIN.replace(b"T#10ms",b"localtime").replace(b"a,b:",b"localtime:time:=T#2s; a,b:")
        for assignment in [b"localtime:=T#1s;",b"fb(q=>localtime);"]:
            p=Project({"f.st":FB,"m.st":src.replace(b"END_PROGRAM",assignment)})
            self.assertEqual([t["ms"] for t in p.timers()],[None,2000])

    def test_xml(self):
        data=b"<r><POU><Declaration><![CDATA["+FB+b"]]></Declaration></POU></r>"
        p=Project({"x.TcPOU":data,"x.st":MAIN,"z.st":b"<!DOCTYPE xml>"})
        self.assertEqual([t["ms"] for t in p.timers()],[10,2000])
        self.assertTrue(p.sources[-1].get("error"))

    def test_literals(self):
        self.assertEqual(literal("t#1s_10ms"),1010)
        for bad in ("t#1s_","t#1s2s","t#0.25ms","t#3s1h","t#1s+1s"):
            self.assertIsNone(literal(bad))
        self.assertEqual(arguments("a:=g(1,2),b:=x")["b"],"x")
        with self.assertRaises(ValueError):
            arguments("p:=5,p:=6")

    def test_depth_and_fanout(self):
        from plcbench.audit.exp141 import nested
        self.assertEqual(nested(12,5,"literal")["statuses"],["depth_limit"]*5)
        self.assertEqual(nested(11,5,"literal")["observed"],[21,22,23,24,25])
        self.assertEqual(nested(1,65,"literal")["statuses"],["path_limit"])

    def test_implications(self):
        from plcbench.networks.linkage import slices
        base=b"""PROGRAM cell
        VAR a:TON; b:TOF; END_VAR
        cond:=NOT (master AND ok); req:=start AND NOT cond;
        a(IN:=req,PT:=T#1s); b(IN:=a.Q AND ok, PT:=T#30ms);"""
        for code,hits in [(base,1),(base.replace(b"master AND",b"master OR"),0),
                          (base.replace(b"req:=",b"IF flag THEN cond:=flag; END_IF; req:="),0)]:
            s,=slices(Project({"x.st":code}))
            self.assertEqual(len(s["context"]["requires"]),hits)
