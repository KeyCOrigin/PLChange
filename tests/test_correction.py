from unittest import TestCase
from plcbench.correction import sections,windows,screen,margin,question


class Checks(TestCase):
    def test_version(self):
        a=sections(b"<Doc><ST>x := x;\n//y := y;</ST></Doc>")
        b=sections(b"<Doc><ST>x := y;</ST></Doc>")
        k,inputs=windows(a,b)
        self.assertEqual(list(screen(inputs[0][0])),[(1,"self_copy")])
        self.assertNotIn("y",question(inputs[0][0],False).splitlines()[1])
        self.assertEqual(margin([[0,1],[0,1]]),0)
        self.assertRaises(ValueError,windows,a,a)
        self.assertRaises(ValueError,sections,b"<!DOCTYPE x><Doc/>")
