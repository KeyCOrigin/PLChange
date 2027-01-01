from itertools import combinations
import unittest

from plcbench.verification.ambiguity import maximal,propose
from plcbench.verification.routing import verify,solve
from plcbench.audit.exp162 import latent


class Ambiguity(unittest.TestCase):
    def test_maximal_all_four_vertex_graphs(self):
        for k in range(64):
            adj=[0]*4
            for i,(a,b) in enumerate(combinations(range(4),2)):
                if k>>i&1:
                    adj[a]|=1<<b
                    adj[b]|=1<<a
            possible=[x for x in range(1,16) if all((x&adj[i])==(x^(1<<i)) for i in range(4) if x>>i&1)]
            wanted={x for x in possible if not any(x!=y and x&y==x for y in possible)}
            self.assertEqual(set(maximal(adj,4)),wanted)

    def test_cliques_are_only_an_upper_bound(self):
        # All four radius-one balls meet pairwise, yet none contains a joint report.
        circles=[{x,x^1,x^2,x^4} for x in [0,3,5,6]]
        self.assertFalse(set.intersection(*circles))
        self.assertTrue(all(x&y for x,y in combinations(circles,2)))

    def test_witnesses_replay_with_real_noise(self):
        for k,b in latent():
            if int(k)>16:
                break
            p=propose(b,3,limit=256)["plan"]
            refs=solve(b,3,["fixed","feedback"])
            verify(b,3,dict(proposed=p))
            self.assertEqual(p["status"],refs["fixed"]["status"])
            if "price" in p:
                self.assertLessEqual(p["price"],refs["fixed"]["price"])
                self.assertGreaterEqual(p["price"],refs["feedback"]["price"])
