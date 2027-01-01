import unittest
from plcbench.probes.hypotheses import job, advance, periods, prompt, replay, universe, FIELDS


class Hypotheses(unittest.TestCase):
    net = dict(blocks=[["ton", 7, ["port", 0]], ["tof", 30, ["q", 0]]], ports=1)

    def test_space(self):
        self.assertEqual(len(list(universe(self.net))), 640)
        self.assertEqual(periods(self.net), (2, 4, 7, 10, 20))
        self.assertEqual(job(self.net, "1671")["signals"], [0]*6+[1]*10)
        self.assertEqual(job(self.net, "0202")["signals"], [1]*2+[0]*7+[1]*7)
        for bad in ("16711", "06", "1781", "0005", "-000"):
            with self.assertRaises(ValueError):
                job(self.net, bad)

    def test_blinding(self):
        for token in ("bitIn0", "stage0.Q"):
            self.assertIn(token, prompt(self.net, False))
            self.assertNotIn(token, prompt(self.net, True))

    def test_beam(self):
        beams, stages = [("", 0.)], []
        for allowed in FIELDS:
            logits = [[0.] * len(allowed) for _ in beams]
            stages.append(dict(prefixes=[s for s, _ in beams], logits=logits))
            beams = advance(beams, logits, allowed)
        self.assertEqual(["00001", "00002", "00003"], replay(stages))
        stages[0]["prefixes"] = ["bad"]
        with self.assertRaises(ValueError):
            replay(stages)
        with self.assertRaises(ValueError):
            advance([("", 0.)], [[float("nan")]], "0")
