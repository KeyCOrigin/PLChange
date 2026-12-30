import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from plcbench.crosscheck import validate_trace
from plcbench.discover import trace_for, run, check_run, SYMBOLS
from plcbench.experiment import Decisions, cases, DELAY, read_rows, checksums
from plcbench.workspace import archived, create, dump, write


class DiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = cases()

    def play(self, key, budget=12, mode="feedback"):
        split, _, job = self.tasks[key]
        policy = Decisions({"kind": "first"})
        with patch("plcbench.discover.Analysis", side_effect=AssertionError("oracle call")):
            log, result = trace_for(job, mode, budget, policy)
        self.assertEqual(len(log), len(policy.items))
        self.assertEqual(validate_trace(dict(trace=log, id=key, split=split), job), len(log))
        return log, result

    def test_delay_backtrack_extend_and_stop(self):
        trace, end = self.play(DELAY[-1])
        self.assertEqual(end, "witness")
        self.assertEqual(trace[0]["observation"]["delta"], [])
        self.assertEqual(trace[1]["strategy"], "vary-history")
        self.assertEqual([r["observation"]["delta"] for r in trace[1:]],
                         [[k] for k in "MUTSQPX"])
        self.assertEqual(self.play(DELAY[-1], len(trace) - 1)[1], "budget")
        self.assertEqual(self.play(DELAY[-1], 12, "blind")[1], "budget")

    def test_multiple_history_scans(self):
        trace, end = self.play("two-tick-history")
        self.assertEqual(end, "witness")
        self.assertGreaterEqual(len(trace[-1]["prefix"]), 2)
        self.assertEqual(trace[-1]["observation"]["outputs"], {"X": [0, 1]})

    def test_new_state_and_coil_removal(self):
        self.assertEqual(self.play("6f513ae2590890bd"), ([], "rejected"))
        self.assertNotEqual(self.play("438ccbd893ddcc9b")[1], "witness")
        self.assertEqual(len(set(SYMBOLS)), 32)

    def test_experiment_replay_checks_feedback_even_with_new_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "data"
            package = Path(directory) / "pack"
            create(archived()[DELAY[-1]], package)
            summary = run(folder, "feedback", 12, package=package)
            self.assertEqual(summary["package"]["found"], 1)
            row, = read_rows(folder)
            row["trace"][0]["observation"]["delta"] = ["M"]
            (folder / "episodes.jsonl").write_text(dump(row) + "\n")
            write(folder / "hashes.json", checksums(folder))
            with self.assertRaisesRegex(ValueError, "Episode mismatch"):
                check_run(folder, package)
