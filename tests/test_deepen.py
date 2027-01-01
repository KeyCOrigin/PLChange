import unittest
from plcbench.verification.deepen import improve
from plcbench.verification.routing import solve,verify
from plcbench.audit.exp184 import samples


class Deepen(unittest.TestCase):
    def test_three_step_limit(self):
        b=next(b for g,i,b in samples() if (g,i)==("known","12"))
        p=improve(b,4)
        verify(b,4,dict(candidate=p["plan"]))
        self.assertEqual(p["plan"]["price"],solve(b,4,["feedback"])["feedback"]["price"])
        self.assertLess(p["plan"]["price"],improve(b,4,depth=3)["plan"]["price"])
        self.assertLessEqual(p["expanded"],64)

    def test_budget(self):
        for d in (2,6):
            with self.assertRaises(ValueError):
                improve({},4,depth=d)
        self.assertEqual(improve({},2)["lookahead"],"closed")
