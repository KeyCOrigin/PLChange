from copy import deepcopy
from functools import lru_cache
from itertools import combinations
from random import Random
import unittest

from plcbench.verification.priced import plan,compare,audit,total,price,STANDARD


class ExactCosts(unittest.TestCase):
    def test_independent_enumeration(self):
        rng = Random(122)
        for n in (3,4,6):
            labels = [i%3 for i in range(n)]
            for _ in range(20):
                table = {str(k):[{rng.randrange(5) for _ in range(2)} for i in labels] for k in range(6)}
                costs = {k:(1,rng.randrange(9),rng.randrange(9000)) for k in table}
                r = compare(labels,table,costs)
                schedules = [sum(price(costs[k],STANDARD) for k in ks)
                    for count in range(1,len(table)+1) for ks in combinations(table,count)
                    if all(labels[i]==labels[j] or any(table[k][i].isdisjoint(table[k][j]) for k in ks)
                           for i,j in combinations(range(n),2))]
                self.assertEqual(min(schedules,default=None),r["fixed"].get("price"))

                @lru_cache(None)
                def oracle(possible):
                    if len({labels[i] for i in possible})==1:
                        return 0
                    candidates = []
                    for k in table:
                        branches = [tuple(i for i in possible if x in table[k][i]) for x in range(5)]
                        if possible in branches:
                            continue
                        fees = [oracle(v) for v in branches if v]
                        if None not in fees:
                            candidates.append(max(fees)+price(costs[k],STANDARD))
                    return min(candidates,default=None)

                self.assertEqual(oracle(tuple(range(n))),r["feedback"].get("price"))

    def test_billing(self):
        table = {"a":[{1},{2}],"b":[{0},{1}]}
        costs = {"a":(1,7,1),"b":(1,1,2)}
        row = plan([0,1],table,costs,True)
        self.assertEqual(row["tree"]["test"],"b")
        self.assertEqual(total(row,3),3000*1022+row["work"])
        bad = deepcopy(row)
        bad["tree"]["branches"].pop("1")
        with self.assertRaises(ValueError):
            audit([0,1],table,costs,bad)
        self.assertEqual(compare([0,1],{}, {})["fixed"]["status"],"unresolved")

    def test_compact(self):
        from plcbench.verification.priced import reduce_actions
        rng = Random(128)
        for _ in range(40):
            labels = [0,1,0,1]
            table = {str(k):[{rng.randrange(4) for _ in range(2)} for i in labels] for k in range(5)}
            for k,v in list(table.items()):
                table[k+"x"] = [{b+10 for b in values} for values in v]
            costs = {k:(1,rng.randrange(4),rng.randrange(400)) for k in table}
            t,c,w = reduce_actions(labels,table,costs)
            self.assertLessEqual(len(t),5)
            self.assertGreater(w,len(t))
            for a in (True,False):
                r = plan(labels,t,c,a)
                self.assertEqual(r.get("price"),plan(labels,table,costs,a).get("price"))
                if "price" in r:
                    audit(labels,table,costs,r)
