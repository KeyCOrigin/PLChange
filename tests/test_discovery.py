import unittest

from plcbench.agent.discover import trace_for
from plcbench.agent.experiment import Decisions
from plcbench.agent.replay import EXAMPLE, FIXTURES, replay
from plcbench.core.data import read, t2_inputs

P067 = "2b1b9a723b0d35a5"


class DiscoveryTests(unittest.TestCase):
    def play(self, key, budget=12, mode="feedback"):
        job = FIXTURES[key] if key in FIXTURES else t2_inputs()[key][1]
        return trace_for(job, mode, budget, Decisions({"kind": "first"}))

    def test_delay_backtrack_extend_and_stop(self):
        trace, end = self.play(P067)
        self.assertEqual(end, "witness")
        self.assertEqual(trace[0]["observation"]["delta"], [])
        self.assertEqual(trace[1]["strategy"], "vary-history")
        self.assertEqual([r["observation"]["delta"] for r in trace[1:]],
                         [[k] for k in "MUTSQPX"])
        self.assertEqual(self.play(P067, len(trace) - 1)[1], "budget")
        self.assertEqual(self.play(P067, 12, "blind")[1], "budget")
        with self.assertRaises(ValueError):
            self.play(P067, 0)

    def test_multiple_history_scans(self):
        trace, end = self.play("two-tick-history")
        self.assertEqual(end, "witness")
        self.assertGreaterEqual(len(trace[-1]["prefix"]), 2)
        self.assertEqual(trace[-1]["observation"]["outputs"], {"X": [0, 1]})
        self.assertEqual(self.play("6f513ae2590890bd"), ([], "rejected"))
        self.assertNotEqual(self.play("438ccbd893ddcc9b")[1], "witness")

    def test_model_decisions_without_weights_or_oracle(self):
        stored, job = read(EXAMPLE), t2_inputs()[P067][1]
        summary = replay(stored, job)
        self.assertEqual(summary["first"]["scan"], 6)
        self.assertEqual(summary["attempts"], ["new_failure", "new_failure", "verified"])
        self.assertEqual(summary["final_mapping"], {"M": "M&N"})
        self.assertEqual(summary["feedback"], "recorded")
        stored["repair"]["decisions"][0]["pick"] = "altered"
        with self.assertRaisesRegex(ValueError, "transcript mismatch"):
            replay(stored, job)

    def test_partial_trace_rejected(self):
        stored, job = read(EXAMPLE), t2_inputs()[P067][1]
        stored["discovery"]["trace"].pop()
        with self.assertRaises(ValueError):
            replay(stored, job)
