from unittest import TestCase
from plcbench.audit.exp266 import interval,margin,PAIRS


class Band(TestCase):
    def test_roundoff(self):
        self.assertEqual(interval([0,1,2,3,4],1,6,1),(16,24))
        self.assertEqual(interval([0,1,2,3,4],1,5,1),(24,24))

    def test_threshold(self):
        # A reset timer is 0, 1, 2... scans old, its healthy counterpart is already saturated.
        paths=[[8]*8,list(range(8)),[8]*8]*2
        data=[("k",[0 if {i%3,j%3}=={0,1} else 8 for i,j in PAIRS],paths)]
        self.assertEqual(margin(data,1,6,0)["known"],3)
        self.assertEqual(margin(data,1,6,1)["known"],3)
        self.assertEqual(margin(data,1,5,1)["known"],3)

    def test_healthy_on_boundary(self):
        paths=[[3]*8,list(range(8)),[8]*8]*2
        data=[("k",[0 if {i%3,j%3}=={0,1} else 8 for i,j in PAIRS],paths)]
        self.assertEqual(margin(data,1,6,0)["known"],3)
        self.assertEqual(margin(data,1,6,1)["known"],0)
        self.assertEqual(margin(data,1,5,1)["known"],3)
