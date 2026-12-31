"""Retrospective oracle diagnostics. Never supply these controls to a repair policy."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from plcbench.ticket_repair import meta, suggest
from scripts.ticket_crosscheck import pack, unpack
from scripts.ticket_gap import cases, workspace, key
from scripts.ticket_repair import discrepancy, submit
from scripts.ticket_run import CACHE, EV, project_for, dump, read, write

OUT=EV/"81-review"


def panels():
    yield from cases()
    for task in read(EV/"80-transfer/intake.json"):
        yield "holdout",task


def qualified():
    for stage in ("75-gap","81-review"):
        yield from unpack(EV/stage/"records.json.gz")


def inspect(t,split,row,dest,flags):
    p,old,g,note=project_for(t)
    (file,line),goal=next(iter(g.items()))
    ix=int(file[:-4])
    original=next(s for s in p.sites[ix] if s.line==line)
    target=workspace(t)[-1][file,line]
    left,right=meta(original.text)[1],meta(target)[1]
    if left.keys() & right.keys():
        kind="shared"
    elif left and not right:
        kind="to_constant"
    elif not left and not right:
        kind="constant"
    else:
        kind="new_variables"
    bad=discrepancy(goal)[0]
    if bad!=row["observed"]:
        raise ValueError("Feedback differs")
    one=SimpleNamespace(sites={ix:[original]},rank=lambda *_:[ix])
    options=suggest(one,note,[bad])
    runs=[submit(p,old,g,a,dest/"direct"/str(i)) for i,a in enumerate(options)]
    prior=[a for a in row["target_trials"] if key(a)==(ix,line)]
    if row["first_site_rank"] and row["first_site_rank"]<=65:
        if [(a["value"],a["result"]) for a in prior]!=[(a["value"],a["result"]) for a in runs]:
            raise ValueError("Different grammar")
    shortcut=[]
    if left and original.key.endswith(":="):
        a=dict(file=ix,line=line,value=str(bad["expected"]).upper())
        shortcut.append(submit(p,old,g,a,dest/"literal"))
    return dict(id=t["id"],split=split,kind=kind,flags=flags,output=goal["kind"],
                rank=row["first_site_rank"],num_previous=len(prior),
                previous=any(a["result"]=="passed" for a in prior),runs=dict(direct=runs,literal=shortcut))


def summarize(rows):
    metrics={}
    for group in ("original","later","holdout"):
        part=[r for r in rows if r["split"]==group]
        def solved(r,m):
            return any(e["result"]=="passed" for e in r["runs"][m])
        panels={}
        for kind in ("shared","to_constant","constant","new_variables","all"):
            block=[r for r in part if kind=="all" or r["kind"]==kind]
            attempts=[r for r in block if r["runs"]["literal"]]
            hits=[r for r in attempts if solved(r,"literal")]
            panels[kind]=dict(n=len(block),prior=sum(r["previous"] for r in block),
                direct=sum(solved(r,"direct") for r in block),
                recovered=[r["id"] for r in block if solved(r,"direct") and not r["previous"]],
                literal_attempts=len(attempts),literal_matches=[r["id"] for r in hits],
                literal_by_type=dict(Counter(r["output"] for r in hits)),
                flagged_hits=[r["id"] for r in hits if r["flags"]],
                no_solution=[r["id"] for r in block if not solved(r,"direct") and not solved(r,"literal")])
        metrics[group]=panels
    return metrics


def check(source=False,save=False):
    path=OUT/"controls.json.gz"
    reference={r["id"]:r for r in qualified()}
    if source or save:
        flags={r["id"]:r["sites"][0]["flags"] for r in read(EV/"76-scope/alignment.json")}
        with TemporaryDirectory() as tmp:
            dest=CACHE/"episodes/controls82" if save else Path(tmp)
            rows=[inspect(t,s,reference[t["id"]],dest/t["id"],
                          flags.get(t["id"],t["accept"][0].get("flags",[]))) for s,t in panels()]
    else:
        rows=unpack(path)
    if [r["id"] for r in rows]!=list(reference):
        raise ValueError("Missing diagnostic")
    report=summarize(rows)
    if save:
        if path.exists():
            raise FileExistsError(path)
        pack(path,rows)
        write(OUT/"controls.json",report)
    if dump(unpack(path))!=dump(rows) or read(OUT/"controls.json")!=report:
        raise ValueError("Controls changed")
    for split,group in report.items():
        print(split,group["all"])
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    check(a.source,a.save)
