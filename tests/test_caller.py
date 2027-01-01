from unittest import TestCase
from plcbench.caller import direct,drives,closed
from plcbench.networks.catalog import build
from plcbench.networks.timeline import run
from plcbench.retention import extract

SRC=b"""FUNCTION_BLOCK Child VAR_INPUT x:BOOL; END_VAR VAR a,b:TON; END_VAR
a(IN:=x,PT:=T#10ms); b(IN:=a.Q,PT:=T#10ms); END_FUNCTION_BLOCK
PROGRAM Main VAR tick:TON; enabled:BOOL:=TRUE; live:BOOL; f:Child; END_VAR
tick(IN:= NOT tick.Q AND enabled,PT:=T#30ms);
IF tick.Q THEN live:=NOT live; END_IF
f(x:=live); END_PROGRAM"""
TASK={"tasks":[dict(us=10000,roots=["main"])]}


def bind(src):
    p,_=build({"a.st":src})
    root,seq,call,_=direct(p,TASK,dict(unit="child"))
    return drives(p,root,seq,call,["x"])


class Source(TestCase):
    def test_toggle(self):
        t=next(t for t in extract({"a.st":SRC}) if t.get("cohort")=="blocks" and t["unit"]=="child")
        m=closed(t["model"],bind(SRC))
        self.assertEqual(m["ports"],[])
        j=dict(cut=4,signals=[0]*10,times=[i*10 for i in range(10)])
        self.assertEqual([x&4 for x in run(m,j)],[0,0,0,4,0,0,0,0,4,0])
        self.assertEqual(run(m,j)[5]&3,3)

    def test_reject(self):
        for variant in (b"IF enabled THEN f(x:=live); END_IF",b"f(x:=live);f(x:=live);",
                        b"live:=true;f(x:=live);",b"f(x:=live);enabled:=FALSE;"):
            self.assertRaises(ValueError,bind,SRC.replace(b"f(x:=live);",variant))
