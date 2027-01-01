import unittest
from plcbench.networks.timeline import channel,run,State
from plcbench.networks.flow_native import program
from test_projection import source


class Timing(unittest.TestCase):
    def test_nested_link(self):
        m=source()["cases"][0]["model"]
        job=dict(signals=[1]*6,times=[0,3,4,10,11,12],cut=3)
        self.assertEqual(channel(run(m,job)),"011133")
        self.assertEqual(channel(run(m,job,1)),"011111")
        self.assertEqual(channel(run(m,job,variant="cold_registers")),"011111")
        self.assertIn("CASE",program(m,0)[0])

    def test_repeat(self):
        m=dict(ops=[["call",0,["const",x,"bool"],None] for x in (1,0)],
               first=[],ports=[],stages=["r_trig"],register=None)
        job=dict(signals=[0,0],times=[0,1],cut=1)
        self.assertEqual(run(m,job),[16+512+(1<<20)]*2)
        self.assertEqual(channel(run(m,job,variant="once")),"10")

    def test_time_passes_during_skips(self):
        for kind,v in (("ton",[0,1]),("tp",[1,0])):
            t=State(kind)
            x=[]
            for now in [2,101]:
                t.invoke(now,1,30)
                x.append(t.q)
            self.assertEqual(x,v)

    def test_reject_untrusted_tokens(self):
        m=source()["cases"][0]["model"]
        m["ops"]=[["set","x",["const",0,"bool"]]]
        with self.assertRaises(ValueError):
            program(m,0)
