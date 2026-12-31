"""Exp55: isolate order, feedback, probe utility, budgets and counterfactual routing."""
import argparse
from collections import Counter
import gzip
from itertools import combinations
from statistics import mean

from plcbench.delegate import problem,run
from plcbench.workspace import read,write,dump
from scripts.history_run import DEST,EV,data,note,load_pair,outcome

OUT = EV/"55-stress"


def distribution(rows):
    deltas = [int(outcome(r["runs"]["reader"]))-int(outcome(r["runs"]["rule"])) for r in rows]
    start = sum(outcome(r["runs"]["rule"]) for r in rows)
    return {str(k):dict(Counter(str(start+sum(d)) for d in combinations(deltas,k))) for k in range(len(rows)+1)}


def metrics(rows):
    return dict(n=len(rows),passed=sum(outcome(r["run"]) for r in rows),
        first=sum(r["run"]["events"][0]["status"]=="verified" for r in rows),
        writes=sum(r["run"]["writes"] for r in rows),probes=sum(r["run"]["probes"] for r in rows),
        failed=[r["id"] for r in rows if not outcome(r["run"])])


def check(save=False):
    first = data("first")
    tasks = read(DEST["first"]/"tasks.json")
    cases = []
    for t,r in zip(tasks,first,strict=True):
        raw,sites,goal = load_pair("first",t)
        p = problem(sites,note(t))
        e = r["runs"]["reader"]["events"][0]
        def fixed(obs):
            return e["action"],e["request"]
        def keep(name,trial):
            cases.append(dict(id=t["id"],kind=t["kind"],arm=name,run=trial))
        for policy in ("rule","reader"):
            for name,options in [("base",{}),("no_probe",dict(mode="write")),
                                 ("no_witness",dict(feedback=False)),("last_witness",dict(reverse=True)),
                                 ("one_write",dict(limit=1)),("two_writes",dict(limit=2))]:
                trial = run(raw,p,goal,policy,fixed,**options)
                if name=="base" and dump(trial)!=dump(r["runs"][policy]):
                    raise ValueError("Baseline changed")
                keep(policy+"_"+name,trial)
        for seed in [-1,*range(1,33)]:
            q = problem(sites,note(t),order=seed)
            if set(q.actions)!=set(p.actions):
                raise ValueError("Permuted hypothesis set changed")
            keep("order_"+str(seed),run(raw,q,goal,"rule"))
    groups = {}
    for key in sorted({r["arm"] for r in cases}):
        group = [r for r in cases if r["arm"]==key]
        groups[key] = dict(total=metrics(group),**{k:metrics([r for r in group if r["kind"]==k])
                                                   for k in ("time","bool")})
    report = dict(arms=groups,allocation=distribution(first))
    path = OUT/"runs.json.gz"
    if save:
        write(OUT/"report.json",report)
        path.write_bytes(gzip.compress(dump(cases).encode(),mtime=0))
    if report!=read(OUT/"report.json") or gzip.decompress(path.read_bytes())!=dump(cases).encode():
        raise ValueError("Stress drift")
    for k,row in groups.items():
        if not k.startswith("order_") or k=="order_-1":
            print(k,*(row["total"][x] for x in ("first","passed","writes","probes")),
                  row["bool"]["passed"],row["time"]["passed"])
    for name in ("first","passed"):
        values = [groups["order_"+str(i)]["total"][name] for i in range(1,33)]
        print(name,min(values),mean(values),max(values),Counter(values))
    return report


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
