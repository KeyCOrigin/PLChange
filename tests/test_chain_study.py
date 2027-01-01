import unittest

from plcbench.networks.chains import extract_plus, instantiate, preset
from plcbench.networks.native import program
from plcbench.networks.study import traces


class ChainStudy(unittest.TestCase):
    def samples(self, body):
        raw = f"""PROGRAM main
VAR a,b:TON; c:R_TRIG; END_VAR
a(IN:=u, PT:=T#0.125s);
{body}
END_PROGRAM""".encode()
        return extract_plus(raw, "st")[0]

    def test_time(self):
        self.assertEqual(preset("t#0.125s"), 125)
        self.assertRaises(ValueError, preset, "t#0.25ms")
        self.assertRaises(ValueError, preset, "cfg.delay + t#1s")

    def test_chain(self):
        samples = self.samples("ok:=a.Q; b(IN:=ok,PT:=cfg.d); c(CLK:=b.Q);")
        m, = [x for x in samples if x["width"]==3]
        self.assertEqual(m["copied"], [1])
        self.assertEqual(m["net"]["ports"], 1)
        self.assertEqual(len(list(instantiate(m["net"]))), 3)
        _, net = next(instantiate(m["net"]))
        self.assertIn("stage2", program(net, 0)[0])
        paths = traces(net, dict(cut=2, times=[0, 150, 200, 250], signals=[1]*4))
        self.assertEqual(paths[0], "0173")
        self.assertEqual(len(paths), 4)

    def test_no_fake_links(self):
        for middle in ("IF u THEN END_IF;", "a(IN:=y);", "a.Q:=FALSE;"):
            self.assertFalse(self.samples(middle+" b(IN:=a.Q, PT:=T#1S);"))
        self.assertFalse(self.samples("x:=a.Q; x:=FALSE; b(IN:=x,PT:=T#2S);"))

    def test_fan_in(self):
        rows = self.samples("b(IN:=v,PT:=T#2S); c(CLK:=a.Q AND NOT b.Q);")
        self.assertEqual(sum(m["width"]==3 for m in rows), 1)
