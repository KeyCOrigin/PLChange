import unittest
from plcbench.observe_state import minimum,disjoint


class Observation(unittest.TestCase):
    def test_distance(self):
        paths=[[[0,31],[0,0]],[[0,15],[0,64]]]
        self.assertEqual(minimum(paths)["n"],3)
        self.assertFalse(minimum(paths,2))
        self.assertTrue(disjoint(paths,7,1))
        self.assertFalse(disjoint(paths,3,1))
        self.assertFalse(minimum([[[0,1],[0,0]],[[0,0],[0,1]]],0))
