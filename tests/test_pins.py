import unittest
from plcbench.networks.pins import inspect
from plcbench.networks.timeline import run


class Pins(unittest.TestCase):
    def test_late(self):
        code=b"PROGRAM p VAR a:ton; END_VAR a(pt:=t#1ms);a.in:=true; END_PROGRAM"
        t,=inspect({"x.st":code})
        r=run(t["model"],dict(times=[0,1,2],signals=[0]*3,cut=1))
        self.assertEqual([v&1 for v in r],[0,0,1])

    def test_mirror(self):
        code=b"FUNCTION_BLOCK p VAR_INPUT tOpen,tClose:TIME; END_VAR VAR aOpen,aClose:TON; END_VAR aOpen(in:=true,pt:=tOpen);aClose(in:=true,pt:=tOpen); END_FUNCTION_BLOCK"
        self.assertEqual(next(inspect({"main.st":code}))["unused"],"tclose")
        self.assertFalse(list(inspect({"main.st":code.replace(b"aClose(in:=true,pt:=tOpen",b"aClose(in:=true,pt:=tClose")})))
