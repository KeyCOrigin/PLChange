import unittest

from plcbench.verification.retest import menu, clocks, diagnose, distance, choose


class Retest(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(list(clocks([0, 1, 2])), [[0, 1, 2], [0, 1, 3]])
        self.assertEqual(len(list(clocks([0, 20, 40]))), 5)

    def test_unknown_clock(self):
        rows = [["00", "00", "03"], ["00", "03", "00"]]
        self.assertEqual(distance(rows, 1, False), 0)
        self.assertEqual(distance(rows[:1], 1, False), 2)
        self.assertEqual(distance(rows[:1], 1, True), 1)

    def test_retest(self):
        net = dict(blocks=[["ton", 30000, ["port", 0]], ["ton", 5000, ["q", 0]]], ports=1)
        job = next(r for r in menu(net) if r["probe"] == "5-15000-3-1-1")
        for k, values in diagnose(net, job).items():
            for v in values:
                self.assertEqual(diagnose(net, job, v)["stages"], [k])
        self.assertIsNone(choose([]))
        self.assertRaises(ValueError, diagnose, net, job, "xxx")
