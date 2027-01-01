from random import Random
import unittest
from plcbench.verification.joint import supports


class Supports(unittest.TestCase):
    def test_against_noisy_words(self):
        rng=Random(200)
        for _ in range(500):
            m=rng.randrange(1,256)
            c=[{rng.randrange(256) for _ in range(rng.randrange(1,4))} for i in range(rng.randrange(2,9))]
            oracle={}
            for i,words in enumerate(c):
                for x in words:
                    for b in [0]+[1<<k for k in range(8) if m>>k&1]:
                        y=(x&m)^b
                        oracle[y]=oracle.get(y,0)|(1<<i)
            self.assertEqual(set(supports(c,m)[0]),set(oracle.values()))

    def test_pairwise_but_no_joint(self):
        masks,_=supports([{k} for k in (0,3,5,6)],7)
        self.assertNotIn(15,masks)
        self.assertTrue({7,11,13,14}.issubset(masks))
