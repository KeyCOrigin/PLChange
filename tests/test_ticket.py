import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.agent.issue_st import scan, aligned
from plcbench.agent.ticket_run import clean


def fixture(body):
    return ('<TcPlcObject><POU><Implementation><ST><![CDATA['+body+
        ']]></ST></Implementation></POU></TcPlcObject>').encode()


class DecisionTests(unittest.TestCase):
    def test_sensitive_prompt_rejected(self):
        with self.assertRaises(ValueError):
            clean("content github_pat_123456789012345")

    def test_prompt_never_receives_target_or_feedback_on_turn_one(self):
        from plcbench.agent.ticket_agent import Project
        from plcbench.agent.ticket_run import Session,episode
        from plcbench.agent.router import Router
        from plcbench.core.data import sha
        import json
        buf=fixture("IF x OR y THEN\r\nEND_IF")
        old={"FB_First.TcPOU":buf,"Second.TcPOU":fixture("b := 4;")}
        p=Project(list(old),old)
        sent=[]
        def reply(raw):
            sent.append(json.loads(raw)["messages"][0]["content"])
            return dict(answer='{"file":0}' if len(sent)%2 else '{"line":1,"value":"x AND y"}',cost=0)
        with TemporaryDirectory() as tmp:
            for i,target in enumerate((b"AND",b"XOR")):
                _,_,goal=next(aligned(buf,buf.replace(b"OR",target)))
                session=Session(str(i),Router(Path(tmp)/"ledger",1,send=reply))
                out=Path(tmp)/str(i)
                events=episode(p,old,{("0.xml",1):goal},"Fix FB_First","agent","binary",session,out,turns=1)
                self.assertEqual(events[0]["result"],"passed" if i==0 else "failed")
                self.assertEqual(events[0]["digest"],sha((out/"1/0.xml").read_bytes()))
        self.assertEqual(sent[:2],sent[2:])
        self.assertNotIn('expected',sent[1])
        self.assertIn('Second',sent[0])

    def test_binary_cannot_see_witness(self):
        from plcbench.agent.ticket_run import observe
        bad=dict(file=3,line=72,value="a",result="failed",digest="digest",bad={"expected":1})
        hidden=observe(bad,"binary")
        self.assertEqual(set(hidden),{"file","line","value","result"})
        self.assertEqual(hidden["result"],"rejected")
        self.assertEqual(observe(bad,"witness")["bad"],bad["bad"])

    def test_schema(self):
        from plcbench.agent.ticket_agent import decode
        self.assertEqual(decode('{"file":false}',["file"]),{})
        self.assertEqual(decode('{"line":-1,"value":"1"}',["line","value"]),{})
        self.assertEqual(decode('{"file":0,"line":1}',["file"]),{})
        self.assertEqual(decode('{"file":2}',["file"]),{"file":2})

    def test_preserve_both_sides_of_wrapper(self):
        from plcbench.agent.ticket_agent import expression_only
        sites=scan(fixture("IF A THEN\nx := 5;\nEND_IF"))
        self.assertEqual(expression_only(dict(line=1,value="IF A AND B THEN"),sites),
                          ({"line":1,"value":"A AND B"},True))
        for n,s in [(1,"ELSIF a THEN"),(2,"y := 1;"),(2,"x := 1; a := TRUE;")]:
            with self.assertRaises(ValueError):
                expression_only(dict(line=n,value=s),sites)
