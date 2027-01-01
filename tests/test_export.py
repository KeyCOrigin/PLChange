import unittest
from plcbench.networks.export import extract


class Export(unittest.TestCase):
    def test_declaration(self):
        raw = b"""<project xmlns="urn:test"><pou><interface><localVars>
        <variable name="a"><type><derived name="TON"/></type></variable>
        <variable name="b"><type><derived name="TOF"/></type></variable></localVars>
        <localVars constant="true"><variable name="delay"><type><TIME/></type>
        <initialValue><simpleValue value="T#1s"/></initialValue></variable></localVars>
        </interface><body><ST><xhtml>a(IN:=x,PT:=delay); b(IN:=a.Q,PT:=T#1s);</xhtml></ST>
        </body></pou></project>"""
        m, = extract(raw,"xml")[0]
        self.assertEqual(m["context"]["times"],{"p0":1000})
        self.assertEqual(extract(raw.replace(b"ST>",b"LD>"),"xml")[0],[])
        self.assertEqual(extract(b"<!DOCTYPE project>"+raw,"xml")[0],[])

    def test_fourth_launch(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from plcbench.audit.exp124 import scan
        with TemporaryDirectory() as d, patch("plcbench.audit.exp124.inventory",return_value=[]):
            self.assertEqual(scan(Path(d),unseen=Path(d),fourth=True)["files"],0)
