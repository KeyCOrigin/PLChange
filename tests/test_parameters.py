import unittest
from plcbench.networks.extract import extract
from plcbench.networks.parameters import assignments, GRID, symbolic, template


class ParameterReplay(unittest.TestCase):
    def sample(self, second="Dur"):
        return f"""PROGRAM p
VAR a : TON; b : TOF; END_VAR
a(IN := x, PT := dur);
b(IN := a.Q, PT := {second});
END_PROGRAM""".encode()

    def test_shared(self):
        self.assertEqual([], extract(self.sample(), "st")[0])
        pairs, _ = extract(self.sample(), "st", symbolic)
        net = template(pairs[0]["net"])
        self.assertEqual(len(GRID), len(list(assignments(net))))
        for _, case in assignments(net):
            self.assertEqual(case["blocks"][0][1], case["blocks"][1][1])

    def test_two(self):
        pairs, _ = extract(self.sample("hold"), "st", symbolic)
        self.assertEqual(len(GRID)**2, len(list(assignments(template(pairs[0]["net"])))))

    def test_reject_nonidentifier_and_unsupported(self):
        for expr in ("hold + 1", "cfg.hold", "f()", "hold, PT := hold", "hold, EN := TRUE"):
            self.assertEqual([], extract(self.sample(expr), "st", symbolic)[0])
