"""Evaluate class representatives and quantify duration aliases caused by slower sampling."""
import argparse
from functools import lru_cache
import gzip

from plcbench.active_history import Verifier,planner,execute
from plcbench.delegate import problem
from plcbench.history import parse_atom
from plcbench.workspace import read,write,dump
from scripts.history_run import EV,DEST,load_pair,note
from scripts.history_active import measure

OUT = EV/"58-resolution"
PERIODS = (1,10,20,50,100,500,1000)


def representative(p):
    order = planner(p)

    @lru_cache(512)
    def plan(remaining,chosen,mode):
        if mode!="compact":
            return order(remaining,chosen,mode)
        # A failed point partitions the same live choices as its first representative.
        # Move duplicates to the end; a pass must still check them all.
        seen,active,deferred = set(),[],[]
        original = order(remaining,chosen,"isolate")
        for i,j in original:
            subset = tuple(k for k in remaining if p.tables[k][i][j]!=p.tables[chosen][i][j])
            if subset and subset not in seen:
                active.append((i,j))
                seen.add(subset)
            else:
                deferred.append((i,j))
        return tuple(active+deferred)
    return plan


def aliases(p,goal):
    base = [parse_atom(s["old"],"time") for s in p.sites]
    values = []
    for i,code in p.actions:
        times = base.copy()
        times[i] = parse_atom(code,"time")
        values.append(times)
    target = values[p.tables.index(goal)]
    result = {}
    for period in PERIODS:
        def ticks(v):
            return [(x+period-1)//period for x in v]
        wrong = []
        for idx,v in enumerate(values):
            if ticks(v)!=ticks(target) or v==target:
                continue
            instant,i = min((min(x,y),i) for i,(x,y) in enumerate(zip(v,target)) if x!=y)
            wrong.append(dict(choice=idx,preset=v,site=i,witness_ms=instant,
                              got=int(instant>=v[i]),want=int(instant>=target[i])))
        result[str(period)] = dict(false_pass=wrong,base_indistinguishable=ticks(base)==ticks(target))
    return dict(before=base,target=target,periods=result)


def evaluate():
    records,clocks = [],{}
    for t in read(DEST["first"]/"tasks.json"):
        raw,sites,goal = load_pair("first",t)
        for real in (True,False):
            p = problem(sites,note(t) if real else "")
            order = representative(p)
            if real and t["kind"]=="time":
                clocks[t["id"]] = aliases(p,goal)
            for key,expected in enumerate([goal] if real else dict.fromkeys(p.tables)):
                outcomes = {}
                for mode in ("isolate","compact"):
                    outcomes[mode] = execute(raw,p,Verifier(expected),order,mode)
                a,b = outcomes.values()
                if ([(e["status"],e["action"],e.get("left")) for e in a["events"]]!=
                        [(e["status"],e["action"],e.get("left")) for e in b["events"]]
                        or a["checked"]<b["checked"]):
                    raise ValueError("Policy changed or extra checks introduced")
                records.append(dict(real=real,id=t["id"],behavior=key,runs=outcomes))
    return records,clocks


def check(save=False):
    records,clocks = evaluate()
    report = {}
    for name,real in (("historical",True),("synthetic",False)):
        report[name] = {mode:measure([r["runs"][mode] for r in records if r["real"]==real])
                        for mode in ("isolate","compact")}
        print(name,report[name])
    totals = {}
    for n in PERIODS:
        seq = [r["periods"][str(n)] for r in clocks.values()]
        totals[str(n)] = dict(false_pass=sum(len(r["false_pass"]) for r in seq),
                              affected=sum(bool(r["false_pass"]) for r in seq),
                              unchanged=sum(r["base_indistinguishable"] for r in seq))
    print("Aliases",totals)
    report.update(periods=totals)
    payload = dump(dict(cases=records,durations=clocks)).encode()
    if save:
        (OUT/"trials.json.gz").write_bytes(gzip.compress(payload,mtime=0))
        write(OUT/"report.json",report)
    if (read(OUT/"report.json")!=report or
            gzip.decompress((OUT/"trials.json.gz").read_bytes())!=payload):
        raise ValueError("Resolution check changed")
    return report


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
