"""Final audit. Lock paired outcomes from the first screen, count distinct response families and update costs."""
from collections import Counter
from ..core.data import ROOT,read,sha
from ..networks.chains import signature
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native
from . import exp241,exp242,exp243,exp244,exp246,exp247,exp248,exp249,exp255,exp265,exp269

BASE=ROOT/"evidence/270-review"


def verify_versions():
    exp241.verify()
    exp247.verify()
    for p in (exp242.BASE,exp243.BASE,exp269.BASE,exp265.BASE,exp255.BASE):
        check_native(p/"result")
    check_native(exp248.BASE/"plan")
    manifest=read_rows(exp248.BASE/"plan/selected.jsonl.gz")
    previous,owners=exp248.registry()
    repos={r["repo"] for r in manifest}
    assert not {r.split("/")[0].lower() for r in repos}&owners
    assert not {sha(r.lower().encode()) for r in repos}&previous["repos"]
    assert not {t["blob"] for t in manifest}&previous["blobs"]
    assert not {t["key"] for t in exp244.cases(exp249.BASE)}&exp249.prior()
    return dict(repos=len(repos),objects=len({r["blob"] for r in manifest}),paths=len(manifest))


def measure(v):
    pooled={}
    for t in v:
        pooled.setdefault(t["response"],[]).append(t)
    for group in pooled.values():
        assert len({(r["one"],r["three"]) for r in group})==1
    return dict(cases=len(v),repos=len({r["repo"] for r in v}),distinct=len(pooled),
                distinct_solved=sum(s[0]["three"] for s in pooled.values()),fixed=sum(t["route"]=="fixed" for t in v),
                phase=sum(t["route"]=="observe" for t in v),active=sum(t["active"] for t in v),
                rescued_repos=len({r["repo"] for r in v if r["patch"]=="rescued"}),
                one=sum(t["one"] for t in v),three=sum(t["three"] for t in v),
                available=sum(t["clock"]=="task" for t in v),task_solved=sum(t["clock"]=="task" and t["three"] for t in v),
                complete=sum(t["complete"] for t in v),solved_repos=len({t["repo"] for t in v if t["three"]}),
                supplemental=Counter(t["patch"] for t in v),cheaper_with_planning=sum(r["net_milli"]>0 for r in v))


def run(out):
    provenance=verify_versions()
    rows=[]
    patches={r["id"]:r for r in read_rows(exp265.BASE/"result/optimal.jsonl")}
    for batch,src,trace,result in exp255.cohorts():
        check_native(result/"result")
        frozen=grouped(read_rows(result/"result/routes.jsonl.gz"),lambda r:r["id"])
        models={r["id"]:r for r in exp244.cases(src)}
        for info,b in exp246.banks(src,trace):
            key=info["id"]
            a,c=frozen.pop(key)
            assert (a["hold"],c["hold"])==(1,3)
            post=patches[key]
            d=c["decision"]
            assert d==post["base"]
            patch=post["selected"]
            delta=0
            if post["outcome"]=="cheaper":
                delta=d["total_milli"]-1000*patch["price"]-post["planning"]
            rows.append(dict(info,batch=batch,unit=models[key]["unit"],file=models[key]["file"],
                             response=signature(b),one=a["decision"]["status"]=="planned",
                             three=d["status"]=="planned",active="feedback" in d.get("branches",[]),
                             route=d.get("method","unresolved"),patch=post["outcome"],sensor=post["sensor"],
                             initial=d.get("price"),after=patch.get("price"),net_milli=delta))
        assert not frozen
    jsonl(out/"paired.jsonl",rows)
    jsonl(out/"unresolved.jsonl",[r for r in rows if not r["three"]])
    return dict(intake=provenance,groups={k:measure(v) for k,v in grouped(rows,
                lambda r:r["batch"]+(".aux" if r["cohort"]=="parallel" else ".linked")).items()})


if __name__=="__main__":
    command(run,__doc__)
