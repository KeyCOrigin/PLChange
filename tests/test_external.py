import unittest
from plcbench.external import Controls,inject
from plcbench.networks.timeline import run


class External(unittest.TestCase):
    def test_hmi(self):
        s="""<script data-tchmi-target-attribute="data-tchmi-trigger" type="application/json">
        [{"event":"click","actions":[{"objectType":"WriteToSymbol","active":true,
        "symbolExpression":"%s%PLC1.GVL.x%/s%","value":{"objectType":"StaticValue","value":true}}]}]</script>"""
        p=Controls()
        p.feed(s.replace('"active":true','"active":false')+s)
        a,=p.actions
        self.assertEqual(a["field"],"$gvl.x")
        t=dict(model=dict(ops=[["call",0,["v",0],["const",10,"time"]]],types=["bool"],
                          first=[0],ports=[],stages=["ton"],register=None),fields=["$gvl.x"])
        j=dict(times=[0,10,20],signals=[1,0,0],cut=1)
        for pos,want in (("before",[0,1,1]),("after",[0,0,1])):
            self.assertEqual([r&1 for r in run(inject(t,a,pos),j)],want)
