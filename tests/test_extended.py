import unittest
from plcbench.networks.callgraph import Project
from plcbench.networks.projection import extract
from plcbench.networks.timeline import run
from test_projection import MAIN,CHILD


class Extension(unittest.TestCase):
    def test_duplicate_roots(self):
        r=extract(Project({"a.st":CHILD,"p.st":MAIN,"copy.st":MAIN}),extended=True)
        self.assertEqual(len(r["cases"]),2)
        self.assertEqual(r["cases"][0]["outputs"],["a.ready","b.ready"])
        self.assertEqual(r["cases"][1]["arcs"]["flag"],["a.ready"])
        self.assertFalse(extract(Project({"a.st":CHILD,"duplicate.st":CHILD,"p.st":MAIN}),
                                 extended=True)["cases"])

    def test_modulo(self):
        def check(divisor):
            code=MAIN.replace(b"CASE step",b"CASE step MOD "+divisor)
            return extract(Project({"a.st":CHILD,"p.st":code}),extended=True)["cases"]
        self.assertFalse(check(b"0"))
        m=check(b"2")[0]["model"]
        self.assertEqual(run(m,dict(times=[0,3,4,11],signals=[1]*4,cut=2))[-1]&15,3)
