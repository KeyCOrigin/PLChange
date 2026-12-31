"""Repeat ticket trials with measured feedback redactions, stimulus order and decoy scopes."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.issue_st import aligned, same
from plcbench.ticket_agent import Project
from plcbench.ticket_repair import meta
from scripts.ticket_crosscheck import pack, unpack
from scripts.ticket_gap import cases, evidence
from scripts.ticket_methods import run
from scripts.ticket_run import CACHE, EV, project_for, read, write, dump, sha

OUT=EV/"78-stress"
CONTROLS=("full","no_note","old_operands","no_inputs","no_outputs")
CUES=("correct","absent","two","false")


def mask(mode,old_names,point):
    x=point["inputs"]
    if mode=="no_outputs":
        return {"inputs":x}
    if mode=="old_operands":
        return dict(point,inputs={k:v for k,v in x.items() if k in old_names})
    if mode=="no_inputs":
        return dict(point,inputs={})
    return point


def witness(rows,seed):
    def rank(v):
        return sha(dump([seed,v[0]]).encode())
    for j,(x,previous,expected) in enumerate(sorted(rows,key=rank),1):
        if not same(previous,expected):
            return dict(inputs=x,observed=previous,expected=expected),j
    raise ValueError("Need a failing test")


def perturb(t,split,reference,dest):
    p,old,g,note=project_for(t)
    (file,line),goal=next(iter(g.items()))
    row=next(s for s in p.sites[int(file.split(".")[0])] if s.line==line)
    names=meta(row.text)[1]
    ablations={}
    for mode in CONTROLS:
        ablations[mode]=run(p,old,g,"" if mode=="no_note" else note,dest/mode,
                            release=lambda point:mask(mode,names,point))
    if evidence(ablations["full"])!=evidence(reference):
        raise ValueError("Different matched control")
    permutations=[]
    cache={}
    for seed in range(16):
        bad,n=witness(goal["rows"],seed)
        token=sha(dump(bad).encode())
        if token not in cache:
            cache[token]={m:run(p,old,g,note,dest/token/m,m,(bad,n))[1:] for m in ("baseline","methods")}
        permutations.append(dict(seed=seed,token=token,steps=n,bad=bad))
    return dict(split=split,id=t["id"],new_inputs=sorted(set(goal["variables"])-names.keys()),
                ablations=ablations,permutations=permutations,runs=cache)


def sample(k,which=-1):
    code=["<TcPlcObject><POU>"]
    for j in range(k):
        expr="selected" if j==which else "selected OR stale"
        code.extend([f'<Method Name="ShowPage{j}"><Implementation><ST><![CDATA[',
                     f'IF {expr} THEN',' display := TRUE;','END_IF',
                     ']]></ST></Implementation></Method>'])
    return "\n".join(code+["</POU></TcPlcObject>"]).encode()


def decoys(dest):
    trials=[]
    for k in (2,4,8,16,32):
        buf=sample(k)
        old={"FB_Badge.TcPOU":buf}
        p=Project(list(old),old)
        for j in range(k):
            site,_,g=next(aligned(buf,sample(k,j)))
            truth={("0.xml",site.line):g}
            labels={"correct":f"ShowPage{j}","two":f"ShowPage{j} and ShowPage{(j+1)%k}",
                    "false":f"ShowPage{(j+1)%k}","absent":""}
            for cue,token in labels.items():
                text="Only selected entries should be shown. "+token
                base=dest/f"{k}-{j}"/cue
                trial={m:run(p,old,truth,text,base/m,m) for m in ("baseline","methods")}
                trials.append(dict(k=k,target=j,line=site.line,cue=cue,runs=trial))
    return trials


def passed(events):
    return events[-1]["result"]=="passed"


def summarize(data):
    results={}
    for split in ("original","later"):
        part=[r for r in data["real"] if r["split"]==split]
        ablations={}
        for k in CONTROLS:
            ok=[r["id"] for r in part if passed(r["ablations"][k])]
            ablations[k]=dict(passed=ok,n=len(part),writes=sum("digest" in e for r in part for e in r["ablations"][k]))
        order={}
        for mode in ("baseline","methods"):
            by_case={}
            for r in part:
                if [a["seed"] for a in r["permutations"]]!=list(range(16)):
                    raise ValueError("Unmatched seed")
                by_case[r["id"]]=[int(passed(r["runs"][a["token"]][mode])) for a in r["permutations"]]
            counts=list(map(sum,zip(*by_case.values(),strict=True)))
            order[mode]=dict(by_seed=counts,by_case={k:sum(v) for k,v in by_case.items()})
        results[split]=dict(ablation=ablations,order=order,
                            uses_new_operands=[r["id"] for r in part if r["new_inputs"]])
    synthetic={}
    for cue in CUES:
        rows=[r for r in data["synthetic"] if r["cue"]==cue]
        for m in ("baseline","methods"):
            def stat(block):
                return dict(n=len(block),passed=sum(passed(r["runs"][m]) for r in block),
                            first=sum(r["runs"][m][1]["result"]=="passed" for r in block))
            synthetic[cue+"_"+m]=dict(stat(rows),by_size={str(k):stat([r for r in rows if r["k"]==k])
                                                          for k in (2,4,8,16,32)})
    return dict(real=results,synthetic=synthetic)


def check(source=False,save=False):
    path=OUT/"records.json.gz"
    if source or save:
        with TemporaryDirectory() as d:
            base=CACHE/"episodes/stress78" if save else Path(d)
            refs={r["id"]:r["runs"]["methods"] for r in unpack(EV/"77-repair/records.json.gz")}
            rows=[perturb(t,s,refs[t["id"]],base/t["id"]) for s,t in cases()]
            data=dict(real=rows,synthetic=decoys(base/"synthetic"))
    else:
        data=unpack(path)
    report=summarize(data)
    if save:
        pack(path,data)
        write(OUT/"report.json",report)
    if dump(unpack(path))!=dump(data) or report!=read(OUT/"report.json"):
        raise ValueError("Perturbation replay mismatch")
    for s,r in report["real"].items():
        print(s,{k:len(v["passed"]) for k,v in r["ablation"].items()},r["order"]["methods"]["by_seed"])
    for k,v in report["synthetic"].items():
        print(k,v["first"],v["passed"],v["n"])
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    check(a.source,a.save)
