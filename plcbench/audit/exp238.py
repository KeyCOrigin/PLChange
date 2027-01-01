"""Validate evidence isolation and count distinct experimental supports across holdout projections."""
from collections import Counter
from ..core.data import ROOT,dump,sha
from .common import command,jsonl,grouped,read_rows
from .exp97 import check_native
from . import exp169,exp203,exp205,exp217,exp218,exp219,exp220,exp224

BASE=ROOT/"evidence/238-review"


def run(out):
    exp217.verify()
    prior,owners=exp218.registry()
    selected=exp203.selected(exp218.BASE)
    repos={r["repo"] for r in selected}
    assert not repos&{r["repo"] for r in exp205.inventory()}
    assert all(t["blob"] not in prior["blobs"] and t["repo"].split("/")[0].lower() not in owners and
               sha(t["repo"].lower().encode()) not in prior["repos"] for t in selected)
    assert len({r.split("/")[0].lower() for r in repos})==len(repos)
    for path in (exp220.BASE/"result",exp224.BASE/"result",exp224.BASE/"bank"):
        check_native(path)
    verified=read_rows(exp220.BASE/"result/cases.jsonl")
    tasks=exp169.tasks(exp219.BASE)
    assert all(t["id"]==r["id"] and t["key"] not in exp219.prior() and r["status"]=="agreed"
               for t,r in zip(tasks,verified,strict=True))
    banks=grouped(read_rows(exp224.BASE/"bank/banks.jsonl.gz"),lambda r:r["case"])
    decisions={r["case"]:r for r in read_rows(exp224.BASE/"result/selection.jsonl")
               if r["setup"]==20 and r["mode"]=="bounded"}
    results=[]
    for t in tasks:
        bank=banks[t["id"]]
        assert [v["view"] for v in bank]==["end","event"]
        exact=sha(dump([v["all"] for v in bank]).encode())
        signatures=[]
        for tag in sorted(bank[0]["all"]):
            job,_=bank[0]["all"][tag]
            signatures.append(sha(dump([job["times"],*[v["all"][tag][1] for v in bank]]).encode()))
        d=decisions[t["id"]]
        results.append(dict(id=t["id"],repo=t["repo"],unit=t["unit"],cohort=t["cohort"],
                            inputs=t["inputs"],complete=t["complete_members"],raw=exact,choice=d["best"],
                            response_multiset=sha(dump(sorted(signatures)).encode())))
    jsonl(out/"paired.jsonl",results)
    jsonl(out/"failed.jsonl",(t for t in results if not t["choice"]))
    return dict(repos=len(repos),support_repos=len({t["repo"] for t in tasks}),selected=len(tasks),
                coverage=Counter(t["cohort"] for t in tasks),
                solved=Counter(r["cohort"] for r in results if r["choice"]),
                with_members=sum(r["complete"] for r in results),
                exact=len({t["raw"] for t in results}),response_multisets=len({t["response_multiset"] for t in results}),
                selected_repos_solved=len({r["repo"] for r in results if r["choice"]}))


if __name__=="__main__":
    command(run,__doc__)
