from unittest import TestCase
from plcbench.audit.exp246 import encode,judge
from plcbench.audit.exp236 import latch


class Logger(TestCase):
    def test_collision(self):
        self.assertEqual(latch([1,2]+[0]*6,3),"0000000013320000")
        self.assertEqual(latch([1]+[0]*7,3,0),"0"*16)
        v=[[0]*8]*3
        bank={"a":[dict(times=list(range(16)),cut=8),[v,v]]}
        self.assertEqual(judge(encode(bank,3))["decision"]["status"],"unresolved")

    def test_sparse(self):
        v=[[0]*8,[1]+[0]*7,[2]+[0]*7]
        bank={"a":[dict(times=list(range(16)),cut=8),[v,v]]}
        self.assertEqual(judge(encode(bank,1))["decision"]["status"],"unresolved")
        self.assertEqual(judge(encode(bank,3))["decision"]["status"],"planned")
