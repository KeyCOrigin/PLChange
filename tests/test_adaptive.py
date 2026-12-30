import unittest

from plcbench.feedback import decode_command, hypotheses
from plcbench.repair_xml import execute
from plcbench.workspace import read
from scripts.build_feeds import OUT, load
from scripts.switch_delay import experiment, monitor


class AdaptiveTest(unittest.TestCase):
    def test_command(self):
        self.assertEqual(decode_command({"cmd": "E 1 3 0"}), {"base": 1, "flip": [3, 0]})
        self.assertEqual(decode_command({"cmd": "P 001 110"}), {"probe": ["001", "110"]})
        for cmd in ["", "E x", "E 0 1 P 000", "E -1 2"]:
            self.assertEqual(decode_command({"cmd": cmd}), {})
        self.assertEqual(decode_command({"cmd": "P 011", "flip": [0]}), {})

    def test_budget(self):
        t = read(OUT / "tasks.json")[0]
        raw, _ = load(t)
        r = execute(raw, t, "limit2")
        self.assertLessEqual(r["probes"], 2)
        self.assertLessEqual(r["writes"], 4)
        for event in r["events"]:
            if "version" in event:
                self.assertIn(event["sites"], hypotheses(event["observation"]))

    def test_observers(self):
        self.assertEqual(monitor("ctu", 3, (1, True), True), (1, True))
        self.assertEqual(monitor("ctu", 3, (1, False), True), (2, True))
        self.assertEqual(monitor("ton", 17, (15, True), False), (0, False))

    def test_switch(self):
        run = experiment()
        self.assertFalse(run["cold"][0]["result"]["passed"])
        self.assertTrue(run["cold"][-1]["result"]["passed"])
        for tag, m in run["observers"].items():
            kind, n = tag.split("-")
            self.assertEqual(m["keep"]["first_raw"], 1)
            self.assertEqual(m["keep"]["after_switch"], int(n) if kind=="ton" else 2*int(n)-1)
            self.assertEqual([k for k, v in m.items() if v["passed"]], ["Anforderung"])
