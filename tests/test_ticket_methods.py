from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from plcbench.ticket_agent import Project
from plcbench.ticket_context import intervals, owner, order
from scripts.ticket_demo import work
from scripts.ticket_scope import spec


def xml(code):
    return f"<TcPlcObject><POU><ST><![CDATA[{code}]]></ST></POU></TcPlcObject>".encode()


class TestContext(unittest.TestCase):
    def test_only_break_equivalent_ties(self):
        body="\n".join(f'<Method Name="{n}"><ST><![CDATA[IF a AND b THEN\nEND_IF]]></ST></Method>'
                       for n in ("Start","Restart"))
        buf=f"<TcPlcObject>{body}</TcPlcObject>".encode()
        data={"file.TcPOU":buf}
        p=Project(list(data),data)
        a,b=[dict(file=0,line=i,value="a OR b") for i in (1,3)]
        self.assertEqual(order(p,data,[a,b],"Restart"),[b,a])
        for note in ("start restart","restartNow","start",""):
            self.assertEqual(order(p,data,[a,b],note),[a,b])
        c=dict(b,value="NOT b")
        self.assertEqual(order(p,data,[a,c],"Restart"),[a,c])

    def test_no_cdata_or_dtd_methods(self):
        self.assertFalse(intervals(xml('// <Method Name="decoy">')))
        self.assertFalse(intervals(b'<!DOCTYPE test><Method Name="ignore"/>'))
        self.assertEqual(owner(xml("v := 0;"),1),"")

    def test_scope_propagates_without_changing_inputs(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=root/"a"
            b=root/"b"
            a.mkdir()
            b.mkdir()
            issue=root/"note"
            issue.write_text("Adjust status")
            for index,(old,new,label) in enumerate((
                ("iBuild := 2;","iBuild := 3;","metadata"),
                ("IF x AND y THEN\nz := TRUE;\nEND_IF","IF z THEN\nz := TRUE;\nEND_IF","disjoint_conditions"),
                ("value := NOT pending;","value := FALSE;","variable_to_constant"),
                ("flag := checked;","IF checked THEN\nflag := TRUE;\nEND_IF","branch_depth"))):
                f="Global_Version.TcGVL"
                (a/f).write_bytes(xml(old))
                (b/f).write_bytes(xml(new))
                result=work(a,issue,root/str(index),b)
                self.assertEqual(result["status"],"review_required")
                self.assertIn(label,result["scope_warnings"][0]["flags"])
                self.assertEqual((a/f).read_bytes(),xml(old))
                if index==0:
                    self.assertTrue(result["local_match"])

    def test_feedback_only_exposes_old_inputs(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            a,b=root/"a",root/"b"
            a.mkdir()
            b.mkdir()
            (root/"note").write_text("Check badge")
            for folder,expr in ((a,"a OR b"),(b,"a OR b OR c")):
                (folder/"Badges.TcPOU").write_bytes(xml("IF "+expr+" THEN\nx := c;\nEND_IF"))
            for mode in ("methods","redacted"):
                out=root/mode
                work(a,root/"note",out,b,method=mode)
                events=json.loads((out/"attempts/events.json").read_text())
                self.assertEqual(set(events[0]["shown"]["inputs"]),set("abc" if mode=="methods" else "ab"))
                if mode=="redacted":
                    self.assertTrue(any(e.get("bad") for e in events[1:]))
                    for e in events[1:]:
                        if e.get("bad"):
                            self.assertNotIn("c",e["shown"]["inputs"])
            with self.assertRaises(ValueError):
                work(a,root/"note",root/"missing",method="redacted")

    def test_last_valid_input(self):
        self.assertEqual(spec((0,3)),(False,0.0))
        self.assertEqual(spec((2,0)),(True,35.98))
        self.assertEqual(spec((2,1,0)),(True,12.5))
