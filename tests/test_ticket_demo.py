import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class Workbench(unittest.TestCase):
    def test_unverified_and_checked_are_distinct(self):
        from plcbench.agent.ticket_demo import work
        sample=Path(__file__).resolve().parents[1]/"fixtures/ticket-demo"
        primary=sample/"before"
        originals={p.name:p.read_bytes() for p in primary.iterdir()}
        with TemporaryDirectory() as tmp:
            out=Path(tmp)
            res=work(primary,sample/"issue.txt",out/"proposal")
            self.assertEqual(res["status"],"unverified")
            self.assertTrue((out/"proposal/patch.diff").is_file())
            res=work(primary,sample/"issue.txt",out/"validated",sample/"reference")
            self.assertEqual(res["status"],"one_expression_verified")
            self.assertEqual(res["actions"],3)
            self.assertEqual(res["file"],"FB_StatusPanel.TcPOU")
            with self.assertRaises(ValueError):
                work(primary,sample/"issue.txt",out/"proposal")
            with self.assertRaises(ValueError):
                work(primary,sample/"issue.txt",primary/"write")
            with self.assertRaises(ValueError):
                work(primary,sample/"issue.txt",out/"private",method="agent")
        self.assertEqual(originals,{p.name:p.read_bytes() for p in primary.iterdir()})
