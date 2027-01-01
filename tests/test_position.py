import unittest

from plcbench.probes.intervene import cases as original, render
from plcbench.probes.position_plan import cases, text
from plcbench.probes.position_score import answer, summary


class PositionControls(unittest.TestCase):
    def test_prompt_identity_and_masking(self):
        original_x = {render(r, "X") for r in original() if not r["delayed"]}
        data = cases()
        self.assertEqual(len(data), 144)
        self.assertEqual(len({r["id"] for r in data}), 144)
        self.assertEqual(original_x, {text(r["bits"], "X") for r in data if r["bits"][-1]})
        for r in data:
            bits = r["bits"]
            self.assertEqual(text(bits, "trim"), text(bits[:-1] + [1 - bits[-1]], "trim"))
            self.assertIn(f"<{bits[-2]}>", text(bits, "mark"))

    def test_tracking_each_position_and_counting_duplicates(self):
        modes = ("X", "trim", "last", "mark")
        data = [dict(r, pred={mode: answer(r, mode) for mode in modes}) for r in cases()]
        stats = summary(data)
        for mode in modes:
            s = stats[mode]
            self.assertEqual((s["correct"], s["four_correct"]), (144, 36))
            self.assertEqual(s["unique_correct"], 66 if mode == "trim" else 132)
            tracks = s["target_tracks"], s["final_tracks"]
            self.assertEqual(tracks, (0, 72) if mode == "last" else (72, 0))
        with self.assertRaises(ValueError):
            summary(data[:-1])

    def test_ties_do_not_count_as_flips(self):
        rows = [dict(r, pred=dict(X=None, trim=0, last=1, mark=1)) for r in cases()]
        stats = summary(rows)["X"]
        self.assertEqual(stats["ties"], 144)
        self.assertEqual(stats["correct"] + stats["target_flips"] + stats["final_flips"], 0)
