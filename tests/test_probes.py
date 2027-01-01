import unittest
from collections import Counter

from plcbench.audit.blocks import Block
from plcbench.audit.common import grouped
from plcbench.probes.cases import cases, question, prompts
from plcbench.probes.score import combine, truth


class ControlledProbes(unittest.TestCase):
    def test_design(self):
        data = cases()
        self.assertEqual(Counter(r["split"] for r in data), dict(prospective=96, order=24, v1=32))
        for item in data:
            text = question(item, "H", False)
            self.assertNotIn(item["id"], text)
            self.assertNotIn(item["split"], text)
            self.assertNotIn("CV=", question(item, "T", False).split("\n")[1])
            self.assertNotIn("history: [", question(item, "S", True))
        texts, ids = prompts(data)
        self.assertEqual((len(texts), len(ids)), (618, 912))
        self.assertEqual(len({item["key"] for item in texts}), len(texts))

    def test_state_interventions(self):
        new = [r for r in cases() if r["split"] == "prospective"]
        for a, b in grouped(new, lambda r: r["pair"]).values():
            x, y = truth(a), truth(b)
            self.assertEqual(a["PV"], b["PV"])
            self.assertEqual(Counter(a["prefix"]), Counter(b["prefix"]))
            self.assertEqual(a["prefix"][-1], b["prefix"][-1])
            self.assertEqual(x["before"][2], y["before"][2])
            if a["kind"] == "edge":
                self.assertEqual(x["before"][0], y["before"][0])
                self.assertNotEqual(x["before"][1], y["before"][1])
            if a["kind"] == "saturation":
                self.assertEqual(x["before"][1:], y["before"][1:])
                self.assertEqual(question(a, "T", True), question(b, "T", True))
            n = sum(t["label"] == "risk" for t in (x, y))
            self.assertEqual(n, dict(edge=1, saturation=1, both_risk=2, both_preserved=0)[a["kind"]])

    def test_letter_swap_cancels_constant_preference(self):
        a, b = dict(A=5, B=3), dict(A=1, B=4)
        self.assertEqual(combine(a, b)["prediction"], "risk")
        self.assertEqual(combine(b, a)["prediction"], "preserved")
        self.assertEqual(combine(a, a)["prediction"], "invalid")
        with self.assertRaises(ValueError):
            combine(dict(A=float("nan"), B=3), a)
