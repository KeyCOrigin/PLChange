import unittest
from plcbench.audit.exp118b import check, verify


class MemoryWindow(unittest.TestCase):
    def test_comparing(self):
        paths = [["0"*16, 0], ["7"*16, 7], ["0"*16, 0], ["0"*8+"60"+"0"*6, 1]]
        rows = [dict(paths=paths, cut=8)]
        self.assertFalse(verify(rows, None)["identified"])
        self.assertTrue(verify(rows, 0)["identified"])
        self.assertFalse(verify(rows, 1)["identified"])

    def test_memory_consistency(self):
        p = [["0"*16, 0]]*4
        check(p, 8, ["0"*16]*4)
        self.assertRaises(ValueError, check, [["0"*16, 1], *p[1:]], 8, ["0"*16]*4)
