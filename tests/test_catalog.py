import unittest
from plcbench.networks.catalog import build,record,scopes,schedule


class Catalog(unittest.TestCase):
    def test_types(self):
        fs={"main.st":b"TYPE Inner : STRUCT a: BOOL := TRUE; END_STRUCT END_TYPE\n"
                       b"TYPE Outer : STRUCT data:Inner; END_STRUCT END_TYPE\n"
                       b"PROGRAM Foo VAR a:Outer; END_VAR END_PROGRAM"}
        p,m=build(fs)
        self.assertEqual(p.defs["foo"][0].variables["a.data.a"]["value"],"true")
        self.assertEqual(m["members"],2)
        for extra in ("a:array[0..3] of int;","a:int;a:int;"):
            with self.assertRaises(ValueError):
                record("type t: struct "+extra+" end_struct end_type")

    def test_isolate(self):
        fs={"a/main.plcproj":b'<Project><Compile Include="../p.st"/><Compile Include="p.st"/></Project>',
            "p.st":b"","a/p.st":b""}
        (_,selected,missing),=scopes(fs)
        self.assertEqual(list(selected),["a/p.st"])
        self.assertTrue(missing)

    def test_cycle(self):
        raw=b'<Task Name="A"><CycleTime>5000</CycleTime><Priority>1</Priority><PouCall><Name>P</Name></PouCall></Task>'
        self.assertIsNone(schedule(raw)["us"])
        self.assertEqual(schedule(b'<!--CycleTime in micro seconds.-->'+raw)["us"],5000)
