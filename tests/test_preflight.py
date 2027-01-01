import unittest
from unittest.mock import patch
from plcbench.audit.exp166 import paired
from plcbench.verification.preflight import live_bank,plan


class PreflightTests(unittest.TestCase):
    def test_scoped_and_replay(self):
        data=paired()
        self.assertEqual([s["status"] for s in data["slices"]],["known","known"])
        for s in data["slices"]:
            bank,blocked=live_bank(s)
            self.assertFalse(blocked)
            with patch("plcbench.verification.routing.solve",side_effect=AssertionError):
                r=plan(bank,s["width"],audit=True)
            self.assertIn("checked",r["plan"])

    def test_reject(self):
        with self.assertRaises(ValueError):
            live_bank(dict(status="unresolved"))
        with self.assertRaises(ValueError):
            plan({},2,depth=4)
        with self.assertRaises(ValueError):
            plan({},2,uses=0)
