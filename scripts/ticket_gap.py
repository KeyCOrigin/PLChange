"""Separate failure to generate a solution from failure to choose it within budget."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.ticket_repair import locate, meta, suggest
from scripts.ticket_budget import STUDIES
from scripts.ticket_crosscheck import pack, unpack
from scripts.ticket_intake import EV, read, write, workspace, sha, dump
from scripts.ticket_repair import discrepancy, submit
from scripts.ticket_run import CACHE, project_for

OUT=EV/"75-gap"


def cases():
    for split, folder in STUDIES.items():
        for task in read(folder/"intake.json"):
            if task["reason"]=="admitted":
                yield split, task


def key(action):
    return action["file"],action["line"]


def history(split):
    folder=EV/"70-repair" if split=="original" else EV/"71-transfer"
    return {r["id"]:r["runs"]["preflight"] for r in unpack(folder/"records.json.gz") if r["runs"]}


def evidence(events):
    return [(e.get("digest"),e.get("result"),e.get("bad")) for e in events]


def guided(mode,p,old,g,note,feedback,sites,base):
    """File and site labels are supplied to these privileged controls only."""
    events=[]
    obs=[feedback]
    used=set()
    for n in (1,2):
        items=suggest(p,note,obs,used)
        if mode=="file":
            items=[v for v in items if any(v["file"]==i for i,j in sites)]
        elif mode=="site":
            items=[v for v in items if key(v) in sites]
        if not items:
            events.append(dict(result="empty"))
            break
        a=items[0]
        used.add((*key(a),a["value"]))
        event=submit(p,old,g,a,base/str(n))
        events.append(event)
        if event["result"]=="passed":
            break
        bad=event.get("bad")
        if bad and bad["inputs"].keys()==feedback["inputs"].keys():
            obs.append(dict(inputs=bad["inputs"],expected=bad["expected"]))
    return events


def diagnose(t,split,ref,base):
    p,old,g,note=project_for(t)
    targets=workspace(t)[-1]
    bad,_=discrepancy(next(iter(g.values())))
    sites={(a["file"],a["line"]) for a in t["accept"]}
    ranking=locate(p,note,bad["inputs"],bad["observed"])
    location=[(i,s.line) for _,i,s in ranking]
    items=suggest(p,note,[bad])
    probes=[]
    for rank,action in enumerate(items,1):
        if key(action) in sites:
            e=submit(p,old,g,action,base/"upper"/str(rank))
            probes.append(dict(rank=rank,**e))
    good=[e["rank"] for e in probes if e["result"]=="passed"]
    runs={mode:guided(mode,p,old,g,note,bad,sites,base/mode) for mode in ("baseline","file","site")}
    if evidence(runs["baseline"])!=evidence(ref[1:]):
        raise ValueError("Original behavior changed for "+t["id"])
    ix,n=next(iter((a["file"],a["line"]) for a in t["accept"]))
    row=next(s for s in p.sites[ix] if s.line==n)
    original=meta(row.text)[1]
    revised=meta(targets[(str(ix)+".xml",n)])[1]
    aliases=[(i,s.line) for _,i,s in ranking if meta(s.text)[0]==meta(row.text)[0]]
    common=original.keys()&revised.keys()
    structural="constant" if not (original or revised) else ("shared" if common else "disjoint")
    if runs["baseline"][-1]["result"]=="passed":
        reason="within_budget"
    elif not probes:
        reason="no_proposal_at_site"
    elif not good:
        reason="incomplete_grammar"
    elif runs["site"][-1]["result"]=="passed":
        reason="site_rank"
    else:
        reason="expression_rank"
    return dict(id=t["id"],split=split,kind=structural,reason=reason,
                sites=len(sites),observed=bad,changed_inputs=len(g[(str(ix)+".xml",n)]["rows"]),
                file_count=len(p.files),first_site_rank=location.index((ix,n))+1 if (ix,n) in location else None,
                sites_considered=len(ranking),same_expression=aliases,first_legal_solution=min(good,default=None),
                ordered_sha=sha(dump(items).encode()),num_candidates=len(items),target_trials=probes,runs=runs)


def summarize(data):
    result={}
    for split in STUDIES:
        part=[row for row in data if row["split"]==split]
        groups={}
        for name in ("all","shared","disjoint","constant"):
            rows=[r for r in part if name=="all" or name==r["kind"]]
            groups[name]=dict(n=len(rows),possible=sum(r["first_legal_solution"] is not None for r in rows),
                             reasons=dict(Counter(r["reason"] for r in rows)),
                             passed={m:sum(r["runs"][m][-1]["result"]=="passed" for r in rows)
                                     for m in ("baseline","file","site")})
        result[split]=groups
    return result


def check(source=False,save=False):
    path=OUT/"records.json.gz"
    if source or save:
        by_id={k:history(k) for k in STUDIES}
        with TemporaryDirectory() as tmp:
            dest=CACHE/"episodes"/"gap" if save else Path(tmp)
            rows=[diagnose(t,split,by_id[split][t["id"]],dest/t["id"]) for split,t in cases()]
    else:
        rows=unpack(path)
    report=summarize(rows)
    if save:
        pack(path,rows)
        write(OUT/"report.json",report)
    if dump(unpack(path))!=dump(rows) or report!=read(OUT/"report.json"):
        raise ValueError("Diagnosis mismatch")
    for split in STUDIES:
        print(split,report[split]["all"])
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    check(a.source,a.save)
