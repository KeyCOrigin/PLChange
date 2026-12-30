import unittest

from plcbench.openplc import Project
from plcbench.workspace import sha
from scripts.native_openplc import compare_tables, scan_table


class NativeVectors(unittest.TestCase):
    def test_scan_order_and_tamper(self):
        p = Project("latch")
        graph = p.template
        versions = {sha(p.original): (p.name, graph)}
        # Lowest bit is prior System_Active, followed by Start_Btn and Stop_Btn.
        table = bytes([0, 1, 1, 1, 0, 0, 0, 0])
        self.assertEqual(scan_table(graph), table)
        self.assertEqual(compare_tables(versions, table)["scans"], 8)
        for changed in (table[:1] + b"\x00" + table[2:], table[:-1], table + b"\x00"):
            with self.assertRaises(ValueError):
                compare_tables(versions, changed)
