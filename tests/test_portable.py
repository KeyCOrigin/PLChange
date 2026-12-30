import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy

from plcbench.portable import Package, inventory
from scripts.check_portable import DATA, read, run


class PortableTest(unittest.TestCase):
    def setUp(self):
        self.spec = read(DATA / "sequence.json")
        self.src = DATA / "sequence"

    def test_contracts_and_negative_controls(self):
        self.assertEqual(run(), read(DATA.parents[1] / "evidence/30-import/checks.json"))

    def test_read_order(self):
        spec = deepcopy(self.spec)
        spec["scan"].append(spec["scan"].pop(0))
        spec["scan"][-1][1] = "Anforderung and Freigabe"
        with self.assertRaisesRegex(ValueError, "disagrees"):
            Package(self.src, spec).inspect()

    def test_invalid_rules(self):
        for rule in ["unknown", "prev.not_a_bit", "x()", "prev.__class__", "1", "Anforderung"]:
            spec = deepcopy(self.spec)
            spec["scan"][0][1] = rule
            with self.assertRaises(ValueError):
                Package(self.src, spec)

    def test_reset_and_drift(self):
        with TemporaryDirectory() as d:
            base = Package(self.src, self.spec)
            dest = Path(d) / "one"
            base.reset(dest)
            copy = Package(dest, self.spec)
            with self.assertRaises(FileExistsError):
                base.reset(dest)
            (dest / "extra").write_text("stale")
            with self.assertRaises(ValueError):
                copy.reset(Path(d) / "two")
            (dest / "link").symlink_to(self.src)
            with self.assertRaises(ValueError):
                inventory(dest)
            self.assertEqual(base.files, inventory(self.src))
