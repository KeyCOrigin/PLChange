from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from plcbench.offline import diagnose,folder


class Offline(unittest.TestCase):
    def test_file(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"a.TcPOU"
            p.write_text("<POU Name='F'><Method Name='MC'><Declaration>VAR x:TON; END_VAR</Declaration>"
                         "<Implementation><ST>x(IN:=y,PT:=t#2s);a:=x.q;</ST></Implementation></Method></POU>")
            self.assertEqual(folder(p.parent)["signals"][0]["ms"],2000)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            diagnose({"bad":[dict(times=[0]*16),[]]},2,20,"trusted")
