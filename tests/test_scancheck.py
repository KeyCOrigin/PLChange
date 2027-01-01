from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from plcbench.verification.scancheck import load,summary,trial,decision
from test_projection import CHILD,MAIN


class Offline(unittest.TestCase):
    def test_local(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/"a.st").write_bytes(CHILD)
            (root/"b.st").write_bytes(MAIN)
            r=load(root)
            t,=r["cases"]
            self.assertTrue(summary(r)["available"][0]["cross_file"])
            b=trial(t,"event")
            plan=decision(b,2,"graph",True)
            self.assertTrue(plan["checked"])
            self.assertEqual(len(b),plan["tests"])

    def test_two_manifests(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/"a.st").write_bytes(CHILD)
            for n in ("one","two"):
                (root/(n+".plcproj")).write_text("<Project/>")
            with self.assertRaises(ValueError):
                load(root)
