import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.agent.issue_st import aligned


def fixture(body):
    return ('<TcPlcObject><POU><Implementation><ST><![CDATA['+body+
        ']]></ST></Implementation></POU></TcPlcObject>').encode()


class AdaptiveRepair(unittest.TestCase):
    def test_disagreement_only_uses_public_hypotheses(self):
        from plcbench.agent.ticket_repair import distinguish
        x={"a":False,"b":False}
        q=distinguish([dict(file=0,line=1,value="a"),dict(file=0,line=1,value="b")],x)
        self.assertIsNotNone(q)
        self.assertNotEqual(q["a"],q["b"])
        self.assertEqual(x,{"a":False,"b":False})

    def test_offline_feedback_repair(self):
        from plcbench.agent.ticket_feedback import repair
        from plcbench.agent.ticket_run import Session
        from plcbench.agent.ticket_agent import Project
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
        from plcbench.agent.ticket_feedback import visible
        point=dict(inputs=dict(a=True),observed=True,expected=False)
        self.assertEqual(visible(point,"outputs"),{})
        self.assertEqual(visible(point,"names"),{"inputs":{"a":False}})
        self.assertEqual(visible(dict(inputs={},observed=5,expected=3),"outputs")["expected"],3)
