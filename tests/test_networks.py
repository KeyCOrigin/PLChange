import unittest

from plcbench.networks.extract import extract, duration
from plcbench.networks.native import program
from plcbench.networks.sim import simulate, difference


def example(first="T#20ms", link="x.Q", gap=""):
    text = f"""PROGRAM unit
    VAR x,y: TON; END_VAR
    x(IN:=a,PT:={first}); {gap} y(IN:={link},PT:=T#10ms);
    END_PROGRAM"""
    return extract(text.encode(), "st")[0]


class SliceChecks(unittest.TestCase):
    def test_duration_and_connection(self):
        self.assertEqual(duration("t#2m3s20ms"), 123020)
        self.assertEqual(len(example(link="x.Q AND NOT b")), 1)
        for kw in (dict(first="pt"), dict(link="a"), dict(link="fun(x.Q)"),
                   dict(gap="END_IF;"), dict(gap="x(IN:=FALSE,PT:=T#5ms);", link="a")):
            self.assertEqual(example(**kw), [])

    def test_propagation_not_instant(self):
        net = example()[0]["net"]
        orig, change = [simulate(net, [1]*8, list(range(0,80,10)), 2, m) for m in (0, 1)]
        self.assertEqual(difference(orig, change, 2, 1), 1)
        self.assertEqual(difference(orig, change, 2), 2)

    def test_reject_text_outside_grammar(self):
        for raw in (b"<!DOCTYPE evil>", b"\xff"):
            self.assertFalse(extract(raw, "tcpou")[0])
        net = example()[0]["net"]
        net["blocks"][0][2] = ["literal", "FALSE);"]
        with self.assertRaises(ValueError):
            program(net, 0)
