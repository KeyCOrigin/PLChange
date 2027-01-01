import unittest
from plcbench.method_scan import inspect


class MethodStorage(unittest.TestCase):
    def test_storage(self):
        def check(decl,duration="1s",extra=""):
            xml=f"""<POU Name="F"><Method Name="M"><Declaration>{decl} a:TON; END_VAR</Declaration>
            <Implementation><ST>a(IN:=x, PT:=T#{duration}); {extra} y:=a.q;</ST></Implementation></Method></POU>"""
            return next(inspect(xml.encode()))["status"]
        self.assertEqual(check("VAR"),"stack_timeout")
        self.assertEqual(check("VAR_INST"),"retained_method")
        self.assertEqual(check("VAR_STAT"),"shared_method")
        self.assertEqual(check("VAR","0s"),"other")
        self.assertEqual(check("VAR",extra="a(IN:=false);"),"other")
