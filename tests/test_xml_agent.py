from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from plcbench.agent.repair_xml import execute
from plcbench.agent.router import Router
from tests.test_contacts import contact_sample
from plcbench.agent.feedback import decode_command, hypotheses


class AgentTest(unittest.TestCase):
    def test_ledger(self):
        calls = []
        def send(payload):
            calls.append(payload)
            return dict(answer="{}", cost=0.0001)
        with TemporaryDirectory() as tmp:
            r = Router(tmp, "0.003", send)
            a = r.call("qwen", "a", 1)
            self.assertEqual(a, r.call("qwen", "a", 1))
            with self.assertRaisesRegex(RuntimeError, "budget"):
                r.call("qwen", "x"*2000, 2)
            self.assertEqual(len(calls), 1)
            self.assertNotIn(b"Authorization", calls[0])

    def test_timeout_debits_reserve(self):
        def timeout(_):
            raise TimeoutError("secret")
        with TemporaryDirectory() as tmp:
            res = Router(tmp, 1, timeout).call("qwen", "x", 1)
            self.assertNotIn("secret", str(res))
            self.assertGreater(float(res["charged"]), 0)
            self.assertEqual(res["error"], "TimeoutError")

    def test_replay_and_visibility(self):
        raw, task = contact_sample()
        row = execute(raw, task, "rule")
        for e in row["events"]:
            self.assertFalse(set(e["observation"]) & {"target", "source", "witness_sha256", "outputs"})
        execute(raw, task, "rule", recorded=row)
        row["events"][0]["sha256"] = "wrong"
        with self.assertRaises(ValueError):
            execute(raw, task, "rule", recorded=row)

    def test_invalid_actions_bounded(self):
        raw, task = contact_sample()
        for a in [{"probe": [""]}, {"base": -1, "flip": [0]}, {"base": 0, "flip": [False]}]:
            row = execute(raw, task, "malformed", chooser=lambda _: a)
            self.assertEqual((row["writes"], len(row["events"])), (0, 6))

    def test_command(self):
        self.assertEqual(decode_command({"cmd": "E 1 3 0"}), {"base": 1, "flip": [3, 0]})
        self.assertEqual(decode_command({"cmd": "P 001 110"}), {"probe": ["001", "110"]})
        for cmd in ["", "E x", "E 0 1 P 000", "E -1 2"]:
            self.assertEqual(decode_command({"cmd": cmd}), {})
        self.assertEqual(decode_command({"cmd": "P 011", "flip": [0]}), {})

    def test_budget(self):
        raw, t = contact_sample()
        r = execute(raw, t, "limit2")
        self.assertLessEqual(r["probes"], 2)
        self.assertLessEqual(r["writes"], 4)
        for event in r["events"]:
            if "version" in event:
                self.assertIn(event["sites"], hypotheses(event["observation"]))
