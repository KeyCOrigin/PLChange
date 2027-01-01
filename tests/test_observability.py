import unittest
from itertools import product
from plcbench.observability import bound,distances,collision,support


class Margin(unittest.TestCase):
    def test_overlap(self):
        for a,b in product(range(16),repeat=2):
            possible=any(max((z^a).bit_count(),(z^b).bit_count())<=1 for z in range(16))
            if possible:
                self.assertIn(collision(a,b,1),range(16))
            else:
                self.assertRaises(ValueError,collision,a,b,1)

    def test_latch_location(self):
        v=[[0]*8,[1]+[0]*7,[2]+[0]*7]
        b={"a":[{},[v,v]]}
        self.assertEqual(bound(distances(b,3,"clean"),"hidden")["gap"],3)
        self.assertEqual(bound(distances(b,3,"drop"),"known")["gap"],0)
        self.assertRaises(ValueError,support,(0,)*7,3,"clean")

    def test_hidden(self):
        v=[[0]*8,[1]*8,[2]*8]
        b={"a":[{},[v,v[::-1]]]}
        d=distances(b,1,"clean")
        self.assertEqual(bound(d,"known")["gap"],8)
        self.assertEqual(bound(d,"hidden")["gap"],0)
