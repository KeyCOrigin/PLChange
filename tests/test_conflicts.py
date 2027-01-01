import unittest
from plcbench.audit.exp108 import collisions, pack, unpack, separate


class Conflicts(unittest.TestCase):
    def test_one_bit(self):
        self.assertEqual(unpack(pack("1230"*4)), "1230"*4)
        for d, n in ((1, 2), (2, 2), (3, 0), (0, 33)):
            src = [dict(stage=i, replica=unpack(i*((1<<d)-1))) for i in (0, 1)]
            self.assertEqual(len(collisions(src)[1]), n)

    def test_same_clock(self):
        src = [dict(stage=i, replica=unpack(i), clock=0) for i in (0, 1)]
        self.assertFalse(separate(src, ["clock"]))
        self.assertTrue(separate(src, ["replica"]))
        self.assertFalse(separate(src, []))
