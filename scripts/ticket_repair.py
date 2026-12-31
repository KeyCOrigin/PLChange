"""Measure public feedback-first repair under a strict three-action cap."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import difflib
import gzip
import json
from tempfile import TemporaryDirectory

from plcbench.issue_st import check_patch,same
from plcbench.ticket_repair import suggest,distinguish
from scripts.ticket_run import (CACHE,EV,STAGES,read,write,sha,dump,project_for,Session,Router,bill)
from scripts.ticket_native import records

OUT=EV/"70-repair"
ARMS=("preflight","probe","last","names","outputs","local_first","model_first","model_after")


def discrepancy(goal,last=False):
    ordered=goal["rows"][::-1] if last else goal["rows"]
    for n,(x,a,b) in enumerate(ordered,1):
        if not same(a,b):
            return dict(inputs=x,observed=a,expected=b),n
    raise ValueError("No failing test")


def visible(bad,arm):
    if arm=="names":
        return dict(inputs={n:(False if type(v) is bool else 0) for n,v in bad["inputs"].items()})
    if arm=="outputs" and bad["inputs"]:
        return {}
    return bad


def submit(p,old,goals,action,out):
    ix=action.get("file",-1)
    if "line" not in action or not 0<=ix<len(p.files):
        return dict(action,result="invalid")
    out.mkdir(parents=True,exist_ok=True)
    path=out/(str(ix)+".xml")
    original=old[p.files[ix]]
    (out/"before.xml").write_bytes(original)
    e=dict(action)
    try:
        r=check_patch(original,path,action["line"],action["value"],goals)
    except ValueError:
        e["result"]="invalid"
    else:
        e.update(result="failed" if r["bad"] else "passed",**r)
    if path.exists():
        e["digest"]=sha(path.read_bytes())
        delta=difflib.unified_diff(original.decode().splitlines(True),path.read_bytes().decode().splitlines(True),
                                  "before.xml",path.name,n=2)
        (out/"patch.diff").write_bytes("".join(delta).encode())
    return e


def repair(arm,p,old,goals,note,session,openings,dest):
    """The controller only receives the filtered measurements, never the goal tables."""
    dest.mkdir(exist_ok=True,parents=True)
    events,obs,used=[],[],set()
    test=next(iter(goals.values()))
    if arm in ("local_first","model_first"):
        opening=openings["write_binary" if arm=="model_first" else "local_binary"][0]
        a={k:v for k,v in opening.items() if k in ("file","line","value")}
        e=submit(p,old,goals,a,dest/"1")
        if "line" in a:
            used.add((a["file"],a["line"],a["value"]))
        e.update(type="write",calls=len(opening["calls"]),reuse=opening["calls"])
        if e.get("digest")!=opening.get("digest"):
            raise ValueError("Different first submission")
        events.append(e)
        if e.get("bad"):
            obs.append(e["bad"])
    else:
        bad,n=discrepancy(test,arm=="last")
        released=visible(bad,arm)
        obs.append(released)
        events.append(dict(type="baseline",checked=n,shown=released))
    while len(events)<3 and events[-1].get("result")!="passed":
        if not obs:
            bad,n=discrepancy(test)
            obs.append(bad)
            events.append(dict(type="baseline",checked=n,shown=bad))
            continue
        options=suggest(p,note,obs,used)
        if arm=="probe" and len(events)==1:
            point=distinguish(options,obs[0]["inputs"])
            if point:
                match=next(((x,y) for x,_,y in test["rows"] if x==point),None)
                if match is None:
                    events.append(dict(type="probe",query=point,result="unavailable"))
                else:
                    seen=dict(inputs=point,expected=match[1])
                    events.append(dict(type="probe",query=point,result="tested",shown=seen))
                    obs.append(seen)
                continue
        request=[]
        action=options[0] if options else {}
        if arm=="model_after" and len(events)==1:
            ix=action.get("file",p.rank(note,[])[0])
            feedback=[dict(result="original failed",bad=obs[0])]
            answer,key=session.ask(p.writer(ix,note,feedback),sites=p.sites[ix])
            request=[key]
            action=dict(answer,file=ix)
        if not action:
            events.append(dict(type="abstain",result="empty"))
            break
        if "line" in action:
            used.add((action["file"],action["line"],action["value"]))
        e=submit(p,old,goals,action,dest/str(len(events)+1))
        e.update(type="write",options=len(options),calls=len(request),requests=request)
        events.append(e)
        if e.get("bad") and arm not in ("names","outputs") and e["bad"]["inputs"].keys()==obs[0].get("inputs",{}).keys():
            obs.append(dict(inputs=e["bad"]["inputs"],expected=e["bad"]["expected"]))
    write(dest/"events.json",events)
    return events


def generate(router,store,base):
    tasks=[t for t in read(STAGES["first"]/"intake.json") if t["reason"]=="admitted"]
    previous={r["id"]:r["runs"] for r in records("first")}
    def one(t):
        uid=t["id"]
        p,old,goals,note=project_for(t)
        session=Session("after/"+uid,router,store.get(uid),unwrap=True)
        runs={k:repair(k,p,old,goals,note,session,previous[uid],base/uid/k) for k in ARMS}
        if router:
            print(uid,[k for k,v in runs.items() if v[-1].get("result")=="passed"],flush=True)
        return dict(id=uid,scalar=all(a["scalar"] for a in t["accept"]),logs=session.logs,runs=runs)
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(one,tasks))


def summarize(rows):
    result={}
    for k in ARMS:
        v={r["id"]:r["runs"][k] for r in rows}
        scalar={r["id"] for r in rows if r["scalar"]}
        if len(v)!=10 or not all(1<=len(e)<=3 for e in v.values()):
            raise ValueError("Bad sample or budget")
        passed=[i for i,e in v.items() if e[-1].get("result")=="passed"]
        all_events=[event for events in v.values() for event in events]
        result[k]=dict(passed=passed,failed=sorted(set(v)-set(passed)),
                       nonscalar=sorted(set(passed)-scalar),
                       by_two=sum(len(v[i])<=2 for i in passed),
                       counts=dict(Counter(e["type"] for e in all_events)),
                       calls=sum(e.get("calls",0) for e in all_events),
                       checked=sum(e.get("checked",0) for e in all_events),
                       writes=sum("digest" in e for e in all_events))
    return dict(usage=bill(rows),arms=result)


def check(live=False,source=False):
    path=OUT/"records.json.gz"
    if live and path.exists():
        raise ValueError("Already saved")
    rows=[] if live else json.loads(gzip.decompress(path.read_bytes()))
    if source or live:
        with TemporaryDirectory() as d:
            rows=generate(Router(CACHE/"repair-ledger","0.20") if live else None,
                          {r["id"]:r["logs"] for r in rows},CACHE/"episodes/repair" if live else Path(d))
    report=summarize(rows)
    if live:
        path.write_bytes(gzip.compress(dump(rows).encode(),mtime=0))
        write(OUT/"report.json",report)
    if read(OUT/"report.json")!=report or gzip.decompress(path.read_bytes()).decode()!=dump(rows):
        raise ValueError("Repair drift")
    print(report["usage"])
    for k,r in report["arms"].items():
        print(k,r["by_two"],len(r["passed"]),len(r["nonscalar"]),r["counts"],r["writes"],r["calls"])
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true")
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    check(a.live,a.source)
