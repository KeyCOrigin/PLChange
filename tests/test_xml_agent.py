from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from plcbench.repair_xml import execute
from plcbench.router import Router
from plcbench.workspace import read
from scripts.build_feeds import OUT, load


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
        task = read(OUT/"tasks.json")[0]
        raw, _ = load(task)
        row = execute(raw, task, "rule")
        for e in row["events"]:
            self.assertFalse(set(e["observation"]) & {"target", "source", "witness_sha256", "outputs"})
        execute(raw, task, "rule", recorded=row)
        row["events"][0]["sha256"] = "wrong"
        with self.assertRaises(ValueError):
            execute(raw, task, "rule", recorded=row)

    def test_invalid_actions_bounded(self):
        task = read(OUT/"tasks.json")[0]
        raw, _ = load(task)
        for a in [{"probe": [""]}, {"base": -1, "flip": [0]}, {"base": 0, "flip": [False]}]:
            row = execute(raw, task, "malformed", chooser=lambda _: a)
            self.assertEqual((row["writes"], len(row["events"])), (0, 6))
