import unittest
from plcbench.verification.synthesize import alphabet, synthesize
from plcbench.networks.study import traces


class Synthesis(unittest.TestCase):
    def test_equivalence(self):
        net = dict(ports=2, blocks=[["ton", 100, ["and", ["port", 0], ["not", ["port", 1]]]],
                                   ["r_trig", 0, ["q", 0]]])
        self.assertEqual(alphabet(net), [[0, 2, 3], [1]])
        record = synthesize(net)
        self.assertEqual(sum(record["counts"]), sum(len(record[k]) for k in ("tested","rejected","dominated")))
        for word in [2, 3]:
            for cut in [2, 3]:
                job = dict(signals=[1, 1, 0, 1], times=[0, 110, 220, 330], cut=cut)
                self.assertEqual(traces(net, job), traces(net, dict(job, signals=[1, 1, word, 1])))
