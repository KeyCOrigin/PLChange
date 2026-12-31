import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.issue_st import scan,parse,interpret,check_patch,aligned
from scripts.ticket_intake import clean
from scripts.ticket_sources import provenance


def fixture(body):
    return ('<TcPlcObject><POU><Implementation><ST><![CDATA['+body+
        ']]></ST></Implementation></POU></TcPlcObject>').encode()


class OpenPatch(unittest.TestCase):
    def test_out_of_scope(self):
        for s in ["1;foo:=0","a // b","z()","(*comment*)","<script/>","a\nb","1.","1 AND"]:
            with self.assertRaises(ValueError):
                parse(s)
        self.assertFalse(scan(b'<!DOCTYPE foo><foo/>'))
        self.assertFalse(scan(fixture("(* IF X THEN *)\n// b := FALSE;")))
        with self.assertRaises(ValueError):
            clean("content github_pat_123456789012345")

    def test_not_an_exact_match(self):
        old=fixture("IF x OR NOT y THEN\r\nk := 0;\r\nEND_IF")
        new=old.replace(b"OR",b"AND")
        a,b,oracle=next(aligned(old,new))
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"1.xml"
            goals={(path.name,1):oracle}
            bad=check_patch(old,path,2,"1",goals)
            self.assertIsNotNone(bad["bad"])
            ok=check_patch(old,path,1,"NOT (NOT x OR y)",goals)
            self.assertEqual(ok,dict(checked=4,bad=None))
            self.assertIn(b"k := 0;\r\n",path.read_bytes())
            with self.assertRaises(ValueError):
                check_patch(old,path,1,"hidden",goals)

    def test_lengths_limits_and_units(self):
        self.assertEqual(interpret(parse("T#5s"),{}),5000)
        self.assertTrue(interpret(parse("x AND LEN(s)>0"),{"x":True,"len(s)":1}))
        self.assertEqual(interpret(parse("LIMIT(MIN(a,b),x,MAX(a,b))"),dict(a=1,x=0.75,b=0)),0.75)
        self.assertEqual(interpret(parse("2+3*4"),{}),14)
        self.assertFalse(interpret(parse("NOT A AND B OR C"),dict(a=True,b=True,c=False)))
        old=fixture("v := LIMIT(a, x, b);")
        self.assertEqual(scan(old)[0].text,"LIMIT(a, x, b)")
        self.assertFalse(list(aligned(old,old.replace(b"a, x",b"unseen, x"))))

    def test_late_edits_rejected(self):
        i=dict(title="note",body="old",createdAt="2020-01-01T00:00:00Z",number=1,
               lastEditedAt="2020-01-03T00:00:00Z",closedAt="2020-01-04T00:00:00Z",
               timelineItems={"nodes":[{"__typename":"ReferencedEvent","commit":{"oid":"x"}}]})
        self.assertFalse(provenance("dummy",i,{"x":("y",1577923200,1577923200)})[1])
        i["timelineItems"]["nodes"].append(dict(__typename="RenamedTitleEvent",createdAt=i["lastEditedAt"]))
        i["lastEditedAt"]=None
        self.assertFalse(provenance("dummy",i,{"x":("y",1577923200,1577923200)})[1])


class DecisionTests(unittest.TestCase):
    def test_prompt_never_receives_target_or_feedback_on_turn_one(self):
        from plcbench.ticket_agent import Project
        from scripts.ticket_run import Session,episode
        from plcbench.router import Router
        from plcbench.workspace import sha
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
        from scripts.ticket_run import observe
        bad=dict(file=3,line=72,value="a",result="failed",digest="digest",bad={"expected":1})
        hidden=observe(bad,"binary")
        self.assertEqual(set(hidden),{"file","line","value","result"})
        self.assertEqual(hidden["result"],"rejected")
        self.assertEqual(observe(bad,"witness")["bad"],bad["bad"])

    def test_schema(self):
        from plcbench.ticket_agent import decode
        self.assertEqual(decode('{"file":false}',["file"]),{})
        self.assertEqual(decode('{"line":-1,"value":"1"}',["line","value"]),{})
        self.assertEqual(decode('{"file":0,"line":1}',["file"]),{})
        self.assertEqual(decode('{"file":2}',["file"]),{"file":2})

    def test_preserve_both_sides_of_wrapper(self):
        from plcbench.ticket_agent import expression_only
        sites=scan(fixture("IF A THEN\nx := 5;\nEND_IF"))
        self.assertEqual(expression_only(dict(line=1,value="IF A AND B THEN"),sites),
                          ({"line":1,"value":"A AND B"},True))
        for n,s in [(1,"ELSIF a THEN"),(2,"y := 1;"),(2,"x := 1; a := TRUE;")]:
            with self.assertRaises(ValueError):
                expression_only(dict(line=n,value=s),sites)


class AdaptiveRepair(unittest.TestCase):
    def test_disagreement_only_uses_public_hypotheses(self):
        from plcbench.ticket_repair import distinguish
        x={"a":False,"b":False}
        q=distinguish([dict(file=0,line=1,value="a"),dict(file=0,line=1,value="b")],x)
        self.assertIsNotNone(q)
        self.assertNotEqual(q["a"],q["b"])
        self.assertEqual(x,{"a":False,"b":False})

    def test_offline_feedback_repair(self):
        from scripts.ticket_repair import repair,Session
        from plcbench.ticket_agent import Project
        old=fixture("IF requested AND armed THEN\nEND_IF")
        target=old.replace(b"AND",b"OR")
        _,_,goal=next(aligned(old,target))
        files={"decoy.TcPOU":fixture("x := 1;"),"test.TcPOU":old}
        p=Project(list(files),files)
        with TemporaryDirectory() as tmp:
            run=repair("preflight",p,files,{("1.xml",1):goal},"accept either condition",
                       Session("offline"),{},Path(tmp))
            self.assertEqual(run[0]["type"],"baseline")
            self.assertNotIn("file",run[0]["shown"])
            self.assertEqual(run[-1]["result"],"passed")
            self.assertLessEqual(len(run),3)

    def test_scalar_is_separate(self):
        from scripts.ticket_repair import visible
        point=dict(inputs=dict(a=True),observed=True,expected=False)
        self.assertEqual(visible(point,"outputs"),{})
        self.assertEqual(visible(point,"names"),{"inputs":{"a":False}})
        self.assertEqual(visible(dict(inputs={},observed=5,expected=3),"outputs")["expected"],3)


class Workbench(unittest.TestCase):
    def test_unverified_and_checked_are_distinct(self):
        from scripts.ticket_demo import work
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
