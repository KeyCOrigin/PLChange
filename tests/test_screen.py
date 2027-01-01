import unittest
from random import Random
from plcbench.verification.screen import inspect,route,separations
from plcbench.verification.priced import catalogue,compare,price,STANDARD


class ScreenTests(unittest.TestCase):
    def test_ball_reduction(self):
        rng=Random(71239)
        for width in (2,3,4):
            for n in (1,2):
                def path():
                    return "0"*8+"".join(format(rng.randrange(1<<width),"x") for _ in range(8))
                bank={str(t):({"times":list(range(16)),"cut":8},
                              [[[path() for _ in range(width+1)] for _ in range(2)] for _ in range(n)])
                      for t in range(3)}
                table,costs=catalogue(bank,width)
                pairs,best,_=separations(bank,width)
                exact={}
                for k,sets in table.items():
                    mask=sum((1<<j) for j,(a,b) in enumerate(pairs) if sets[a].isdisjoint(sets[b]))
                    cost=(price(costs[k],STANDARD),costs[k],k)
                    exact[mask]=min(cost,exact.get(mask,cost))
                self.assertEqual(exact,best)
                features=inspect(bank,width)
                if features["reason"]=="single":
                    self.assertEqual(features["value"],compare(list(range(width))*n,table,costs)["fixed"]["price"])

    def test_no_action(self):
        self.assertEqual(inspect({},2)["reason"],"empty")
        with self.assertRaises(ValueError):
            route(dict(gap=0),uses=0)

    def test_direct_dispatch_does_not_solve(self):
        from unittest.mock import patch
        from plcbench.verification.routing import execute
        from plcbench.verification.preview import preview
        bank={"a":({"times":list(range(16)),"cut":8},[[["0"*16,"0"*16,"2"*16]]])}
        with patch("plcbench.verification.routing.solve",side_effect=AssertionError):
            self.assertTrue(execute(bank,2,screen=preview)["direct"])

    def test_unresolvable_avoids_tree_and_catalogue(self):
        from unittest.mock import patch
        from plcbench.verification.compact import select
        from plcbench.verification.routing import verify
        bank={"a":({"times":list(range(16)),"cut":8},[[["0"*16,"0"*16,"0"*15+"3"]]])}
        with patch("plcbench.verification.routing.catalogue",side_effect=AssertionError):
            p=select(bank,2)["plan"]
        self.assertEqual(p["status"],"unresolved")
        verify(bank,2,{"conflict":p})

    def test_fixed_masks_match_full_replay(self):
        from plcbench.verification.compact import fixed
        from plcbench.verification.routing import solve,verify
        rng=Random(781)
        for width in (2,3,4):
            for i in range(6):
                def path():
                    return "0"*8+"".join(format(rng.randrange(1<<width),"x") for _ in range(8))
                bank={str(k):({"times":list(range(16)),"cut":8},
                               [[[path() for _ in range(width+1)] for _ in range(2)] for _ in range(2)])
                      for k in range(2)}
                a=fixed(bank,width)
                b=solve(bank,width,["fixed"])["fixed"]
                self.assertEqual(a.get("price"),b.get("price"))
                verify(bank,width,{"static":a})

    def test_short_witness_skips_planner(self):
        from unittest.mock import patch
        from plcbench.verification.bounded import recommend
        from plcbench.verification.routing import verify
        def test(labels,dt):
            paths=["0"*16]+["0"*8+("8" if j in labels else "0")*8 for j in range(4)]
            return {"cut":8,"times":[i*dt for i in range(16)]},[[paths]]
        bank={"split":test([0,1],2),"left":test([0],2),"right":test([3],2),
              "costly":test([1,3],200)}
        with patch("plcbench.verification.routing.solve",side_effect=AssertionError):
            p=recommend(bank,4)["plan"]
        self.assertIn("tree",p)
        self.assertEqual(p["rounds"],2)
        verify(bank,4,{"policy":p})

    def test_three_test_lower_bound(self):
        from plcbench.audit.exp160 import scenario,SCHEDULES
        from plcbench.verification.bounded import dispatch
        deep=scenario((1,3,7),SCHEDULES["flat"])
        result=dispatch(deep,4)
        self.assertEqual(result["features"]["fixed_floor"],3090)
        self.assertEqual(result["plan"]["price"],2060)
        expensive=scenario((1,2,4,5,6),SCHEDULES["skew"])
        self.assertEqual(dispatch(expensive,4)["choice"],"fixed")
        self.assertEqual(dispatch(expensive,4)["plan"]["price"],3285)
        with self.assertRaises(ValueError):
            dispatch(deep,4,limit=9)

    def test_triangle_does_not_imply_coverage(self):
        from plcbench.audit.exp160 import scenario,SCHEDULES
        from plcbench.verification.bounded import dispatch
        bank=scenario((1,2,3,5),SCHEDULES["skew"])
        self.assertEqual(dispatch(bank,4)["choice"],"fixed")
        t=dispatch(bank,4,triples=True)
        self.assertEqual(t["choice"],"feedback")
        self.assertLess(t["plan"]["price"],t["features"]["fixed_floor"])

    def test_third_stage_with_hidden_versions(self):
        from plcbench.audit.exp162 import latent
        from plcbench.verification.third import fallback
        from plcbench.verification.routing import verify
        bank=next(bank for k,bank in latent() if k=="21")
        d=fallback(bank,3)
        self.assertLessEqual(d["features"]["visited"],64)
        self.assertEqual(d["plan"]["price"],3450)
        verify(bank,3,{"guarded":d["plan"]})
