"""Counterexample planning and exhaustive one-field perturbations. No model access."""
import argparse
from collections import defaultdict
from itertools import product

from plcbench.tickets import CODES, FIELDS
from plcbench.timing import episode, verify
from plcbench.workspace import ROOT, read, write, dump
from scripts.adaptive_xml import archive

OUT = ROOT/"evidence/41-planning"
ARMS = {
    "write": dict(strategy="write"), "fixed": dict(strategy="fixed"),
    "dynamic": dict(strategy="dynamic"), "partition": dict(strategy="partition"),
    "no_witness": dict(strategy="dynamic",feedback=False), "cold_only": dict(cold=True),
}


def corruptions():
    for a in CODES:
        yield a,"","unknown"
        for b in CODES:
            changed = [name for name, x,y in zip(FIELDS,a,b) if x!=y]
            if len(changed)==1:
                yield a,b,changed[0]


def simulate():
    rows=[]
    for target, prior, field in corruptions():
        for name,opts in ARMS.items():
            runs=[episode(target,prior,steps=k,**opts) for k in range(1,7)]
            rows.append(dict(target=target,prior=prior,field=field,arm=name,runs=runs))
    return rows


def metrics(rows):
    six = [r["runs"][-1] for r in rows]
    return dict(n=len(rows),budget=[sum(r["runs"][k]["passed"] for r in rows) for k in range(6)],
                writes=sum(r["writes"] for r in six),probes=sum(r["probes"] for r in six),
                observed_ticks=sum(r["observed_ticks"] for r in six),
                checks=sum(e.get("proof",{}).get("tested",0) for r in six for e in r["events"]),
                false_pass=sum(not r["passed"] and r["events"][-1].get("proof",{}).get("ok",False)
                               for r in six),
                failed=[[r["target"],r["prior"]] for r in rows if not r["runs"][-1]["passed"]])


def check(save=False):
    rows=simulate()
    archive(OUT/"runs.jsonl.gz","".join(dump(r)+"\n" for r in rows).encode(),save)
    groups=defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[r["field"]][r["arm"]].append(r)
        if r["field"]!="unknown":
            groups["perturbed"][r["arm"]].append(r)
    result={k:{arm:metrics(r) for arm,r in cases.items()} for k,cases in groups.items()}
    result["planner_precomputation"] = dict(public_pairs=len(CODES)**2, transitions=sum(
        verify(a,b)["tested"] for a,b in product(CODES, repeat=2)))
    if save:
        write(OUT/"report.json",result)
    if read(OUT/"report.json")!=result:
        raise ValueError("Planner drift")
    for k in ("unknown","perturbed"):
        print(k,{a:s["budget"] for a,s in result[k].items()})
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
