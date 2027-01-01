import unittest
from plcbench.audit.exp246 import encode
from plcbench.audit.exp265 import extra


class ExtraChannel(unittest.TestCase):
    def test_mapping(self):
        v=[[0]*8,[1]*8,[2]*8]
        b=encode({"a":[{},[v,v]]},3)
        a=[[[0]*8],[[10]*8],[[20]*8]]
        c=extra(b,{("a",0):a,("a",6):a},0,15,1)
        self.assertEqual([s[-8:] for s in c["a"][1][0][0]],["0"*8,"1"*8,"6"*8,"0"*8])
        self.assertEqual(b,extra(b,{("a",0):a,("a",6):a},0,21,3))
