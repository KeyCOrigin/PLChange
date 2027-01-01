import unittest

from plcbench.networks.callgraph import Project
from plcbench.networks.flow import Reader,expression,tokens


def body(text):
    return next(Project({"x.st":("PROGRAM main\nVAR timer:TON;END_VAR\n"+text).encode()}).all())


class SyntaxTest(unittest.TestCase):
    def test_nested(self):
        s,=Reader(body("""case x of 0,2: if a then x:=1; elsif b then x:=0; end_if;
        1: timer(IN:=TRUE, PT:=T#3s, Q=>out); timer(IN:=FALSE); else x:=0; end_case;""")).parse()
        self.assertEqual(len(s.arms),2)
        self.assertEqual(len(s.arms[0][1][0].arms),2)
        self.assertEqual(s.arms[1][1][0].arms,{"q":"out"})

    def test_invalid(self):
        for code in ("if a then x:=true;", "for i:=0 to 9 do end_for;", "timer(IN:=a,IN:=b);",
                     "case x of 1: x:=0; end_if;", "timer(in:=x,pt:=t#1s"):
            with self.assertRaises(ValueError):
                Reader(body(code)).parse()
        self.assertEqual(expression(tokens("arr[1]")),["unsupported"])
        self.assertEqual(expression(tokens("a and i+1>=3"))[2][0],">=")
