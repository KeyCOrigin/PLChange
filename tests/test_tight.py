import unittest
from plcbench.audit.exp162 import latent
from plcbench.verification.third import fallback
from plcbench.verification.routing import verify,solve


class TightBound(unittest.TestCase):
    def test_known_loose_floors(self):
        for k,b in latent():
            if k in ("130","220"):
                p=fallback(b,3,tight=True)
                q=solve(b,3,["fixed","feedback"])
                verify(b,3,dict(candidate=p["plan"]))
                self.assertEqual(q["fixed"]["price"],p["features"]["fixed_floor"])
                self.assertEqual(q["feedback"]["price"],p["plan"]["price"])
                self.assertEqual(p["choice"],"feedback")
                self.assertEqual(fallback(b,3)["choice"],"fixed")
