import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from plcbench.timing import CODES, bank, episode, expected, timeline, verify
from plcbench.tickets import tickets, message
from scripts.evaluate_intent import exhaustive
from scripts.intent_calls import call, decode


class IntentChecks(unittest.TestCase):
    def test_disjoint(self):
        groups = []
        for name in ("development", "holdout"):
            rows = tickets(name)
            groups.append({r["target"] for r in rows})
            self.assertEqual(len(rows), 36)
            self.assertEqual(len(groups[-1]), 18)
            for t in rows:
                self.assertNotIn(t["target"], message(t["text"]))
                self.assertNotIn(t["id"], message(t["text"]))
        self.assertFalse(groups[0] & groups[1])
        self.assertEqual(groups[0] | groups[1], set(CODES))

    def test_reachable_pairs(self):
        self.assertEqual(exhaustive(), {"cold_pass":72, "switch_pass":36,
                                        "cold_fail":1224, "switch_fail":1260})

    def test_history(self):
        for code in CODES:
            for word in bank(False):
                self.assertEqual(timeline(code, word)[-1], expected(code, word))
        self.assertTrue(verify("S210","S211",True)["ok"])
        self.assertFalse(verify("S210","S211")["ok"])
        self.assertEqual(timeline("E211", "1|101"), [0,0,0,1])
        self.assertEqual(timeline("R210", "11|10"), [0,1,0,0])

    def test_invalid_prediction_is_charged(self):
        r=episode("S310", None, steps=1)
        self.assertFalse(r["passed"])
        self.assertEqual((r["writes"],r["events"][0]["action"]),(0,"invalid"))
        self.assertIsNone(decode('{"code":"E101"}'))
        self.assertIsNone(decode('{"code":"R200","label":true}'))

    def test_api_reserve_and_cache(self):
        with TemporaryDirectory() as d, patch("scripts.intent_calls.CACHE",Path(d)):
            item = ("mock","a","qwen-none","testing")
            fake = lambda body: {"usd":"0.0001","code":"R301"}
            self.assertEqual(call(item,fake),call(item,lambda body: self.fail("uncached")))
            with patch("scripts.intent_calls.CAP",0):
                with self.assertRaisesRegex(RuntimeError,"budget"):
                    call(("mock","b",*item[2:]),fake)

    def test_bound_and_final_oracle(self):
        for code in CODES:
            for n in (1,3,6):
                r = episode(code,"R200",steps=n)
                self.assertLessEqual(len(r["events"]), n)
                self.assertLessEqual(r["writes"],4)
                self.assertEqual(r["passed"], r["events"][-1]["choice"] == code)
        r = episode("E211","E210",cold=True)
        self.assertTrue(r["events"][0]["proof"]["ok"])
        self.assertFalse(r["passed"])
