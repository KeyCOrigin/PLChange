"""One-shot and rejection budgets, paired decisions and missed counterexamples."""
import argparse
from collections import Counter
from itertools import product
from math import comb,log,ceil

from scripts.ticket_native import records
from scripts.ticket_run import EV,STAGES,MODES,stats,read,write

OUT=EV/"67-stress"


def pair(left,right):
    a,b=set(left),set(right)
    x,y=len(a-b),len(b-a)
    # Descriptive only. Issues from the same repository need not be independent.
    return dict(only_a=sorted(a-b),only_b=sorted(b-a),both=sorted(a&b),net=x-y,
        sign_tail=min(1,2*sum(comb(x+y,k) for k in range(min(x,y)+1))/(2**(x+y))))


def sampling(t):
    rows=[]
    for e in t["accept"]:
        p=e["changed"]/e["n"]
        row=dict(file=e["file"],line=e["line"],n=e["n"],different=e["changed"],
                 p_miss={str(k):(1-p)**k for k in (1,4,8,16,32,64,128)},
                 need95=1 if p==1 else ceil(log(.05)/log(1-p)))
        rows.append(row)
    return rows


def analyze():
    entries=records("first")
    notes={t["id"]:t for t in read(STAGES["first"]/"intake.json")}
    group={r["id"]:r for r in entries if r["runs"]}
    def passed(key,limit):
        return [i for i,r in group.items() if r["runs"][key][-1]["result"]=="passed"
                and len(r["runs"][key])<=limit]
    indexed={r["id"]:dict(model=r["locator"] in r["truth"],
                rank=next((k for k,v in enumerate(r["lexical"],1) if v in r["truth"]),None)) for r in entries}
    loc=pair([i for i,r in indexed.items() if r["model"]],[i for i,r in indexed.items() if r["rank"]==1])
    # No inspection of true rank at decision time.
    by_size={}
    for cutoff in (5,10,20,30,40,50):
        ids=[r["id"] for r in entries if r["files"]>=cutoff]
        by_size[str(cutoff)]=dict(n=len(ids),local=sum(indexed[i]["rank"]==1 for i in ids),
                                  model=sum(indexed[i]["model"] for i in ids))
    miss={i:sampling(notes[i]) for i in group}
    signal={}
    for kind,limit in product(("binary","witness"),(1,2,3)):
        tag=f"{kind}_{limit}"
        sig=signal[tag]={}
        local=passed("local_"+kind,limit)
        for method in MODES:
            k=method+"_"+kind
            v=stats({i:r["runs"][k][:limit] for i,r in group.items()})
            v["vs_local"]=pair(v["passed"],local)
            v["scalar"]=[i for i in v["passed"] if all(x["scalar"] for x in notes[i]["accept"])]
            v["nonscalar"]=[i for i in v["passed"] if i not in v["scalar"]]
            v["value_by_cost"]={}
            # One verified edit is assigned a utility of 100; a request costs 1.
            for charge in (1,5,10,20):
                v["value_by_cost"][str(charge)]=100*len(v["passed"])-charge*v["attempts"]-v["calls"]
            sig[method]=v
    outcomes={}
    for name in group[next(iter(group))]["runs"]:
        counts=Counter()
        for i,r in group.items():
            locs={(v["file"],v["line"]) for v in notes[i]["accept"]}
            for e in r["runs"][name]:
                if e["file"] not in {a for a,b in locs}:
                    reason="other_file"
                elif "line" not in e:
                    reason="no_expression"
                elif (e["file"],e["line"]) not in locs:
                    reason="other_line"
                else:
                    reason=e["result"]
                counts[reason]+=1
        outcomes[name]=dict(counts)
    return dict(location=loc,rank=indexed,by_size=by_size,miss=miss,methods=signal,diagnostics=outcomes)


def check(save=False):
    result=analyze()
    if save:
        write(OUT/"report.json",result)
    if read(OUT/"report.json")!=result:
        raise ValueError("Stress summary differs")
    print("net locator",result["location"]["net"],"sign tail",result["location"]["sign_tail"])
    print("conditions",result["by_size"])
    for k,m in result["methods"].items():
        print(k,{s:(len(v["passed"]),len(v["nonscalar"])) for s,v in m.items()})
    print("diagnostics",result["diagnostics"]["agent_witness"])
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
