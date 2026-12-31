import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.agent.issue_st import scan,parse,interpret,check_patch,aligned


def fixture(body):
    return ('<TcPlcObject><POU><Implementation><ST><![CDATA['+body+
        ']]></ST></Implementation></POU></TcPlcObject>').encode()


class OpenPatch(unittest.TestCase):
    def test_out_of_scope(self):
        for s in ["1;foo:=0","a // b","z()","(*comment*)","<script/>","a\nb","1.","1 AND"]:
            with self.assertRaises(ValueError):
                parse(s)
        self.assertFalse(scan(b'<!DOCTYPE foo><foo/>'))
        self.assertFalse(scan(fixture("(* IF X THEN *)\n// b := FALSE;")))

    def test_not_an_exact_match(self):
        old=fixture("IF x OR NOT y THEN\r\nk := 0;\r\nEND_IF")
        new=old.replace(b"OR",b"AND")
        a,b,oracle=next(aligned(old,new))
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"1.xml"
            goals={(path.name,1):oracle}
            bad=check_patch(old,path,2,"1",goals)
            self.assertIsNotNone(bad["bad"])
            ok=check_patch(old,path,1,"NOT (NOT x OR y)",goals)
            self.assertEqual(ok,dict(checked=4,bad=None))
            self.assertIn(b"k := 0;\r\n",path.read_bytes())
            with self.assertRaises(ValueError):
                check_patch(old,path,1,"hidden",goals)

    def test_lengths_limits_and_units(self):
        self.assertEqual(interpret(parse("T#5s"),{}),5000)
        self.assertTrue(interpret(parse("x AND LEN(s)>0"),{"x":True,"len(s)":1}))
        self.assertEqual(interpret(parse("LIMIT(MIN(a,b),x,MAX(a,b))"),dict(a=1,x=0.75,b=0)),0.75)
        self.assertEqual(interpret(parse("2+3*4"),{}),14)
        self.assertFalse(interpret(parse("NOT A AND B OR C"),dict(a=True,b=True,c=False)))
        old=fixture("v := LIMIT(a, x, b);")
        self.assertEqual(scan(old)[0].text,"LIMIT(a, x, b)")
        self.assertFalse(list(aligned(old,old.replace(b"a, x",b"unseen, x"))))
