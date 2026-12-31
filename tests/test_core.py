import unittest

from plcbench.core import compile_scan, parse
from plcbench.core.data import t2_inputs
from plcbench.core.mapping import migrate, validate


class ScanTests(unittest.TestCase):
    def test_before_and_after_writes(self):
        rows, _ = parse("X M;M A;Y M", "A", "XY")
        scan = compile_scan(rows, "A")
        state = scan(frozenset(), 1)
        self.assertEqual(state, {"M", "Y"})
        self.assertEqual(scan(state, 0), {"X"})

    def test_polarity_and_parallel_paths(self):
        rows, _ = parse("X Ab aB", "AB", "X")
        scan = compile_scan(rows, "AB")
        self.assertEqual(["X" in scan(frozenset(), i) for i in range(4)], [False, True, True, False])

    def test_bad_pin_duplicate_or_unknown_write(self):
        for code in ("X A;X A", "X Y", "A X;X A", "X ", "Y A"):
            with self.subTest(code=code), self.assertRaises(ValueError):
                parse(code, "A", "X")

    def test_t2_payload_has_no_labels(self):
        data = t2_inputs()
        self.assertEqual(len(data), 104)
        self.assertEqual(sum(split == "dev" for split, _ in data.values()), 24)
        for _, job in data.values():
            self.assertEqual(set(job), {"I", "O", "old", "new"})
            for side in ("old", "new"):
                parse(job[side], job["I"], job["O"])

    def test_switch_assignments_share_one_old_snapshot(self):
        job = t2_inputs()["2b1b9a723b0d35a5"][1]
        swap = {"M": "N", "N": "M"}
        validate(job, swap)
        self.assertEqual(migrate(frozenset({"M"}), swap), {"N"})
        self.assertEqual(migrate(frozenset({"M"}), {"M": "M&N", "N": "!N"}), {"N"})
        for bad in ({"X": "0"}, {"M": "A"}, {"Q": "?"}, {"N": "open()"}, {"Z": "0"}):
            with self.assertRaises(ValueError):
                validate(job, bad)
        with self.assertRaises(ValueError):
            validate(t2_inputs()["6f513ae2590890bd"][1], {})
