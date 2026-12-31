"""Trace repeated failures and distinguish wrong-site edits from wrong expressions."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import gzip
import json
from itertools import combinations

from plcbench.ticket_repair import locate,meta,suggest
from plcbench.issue_st import interpret,parse,same
from scripts.ticket_run import CACHE,EV,STAGES,read,write,sha,dump,project_for
from scripts.ticket_repair import discrepancy,submit

OUT=EV/"72-budget"
STUDIES={"original":STAGES["first"],"later":EV/"71-transfer"}
ARMS=("continue","move","extend")


def rules(site,observations):
    inputs=observations[0]["inputs"]
    if not inputs or type(observations[0]["expected"]) is not bool:
        return
    known=meta(site.text)[1]
    for key,v in sorted(inputs.items()):
        if type(v) is bool and key not in known:
            yield key
            yield "NOT "+key
    numbers=[n for n,v in sorted(inputs.items()) if type(v) is not bool and n not in known]
    for a,b in combinations(numbers,2):
        for op in ("<>","=",">","<"):
            yield a+" "+op+" "+b
    if len(known)==1:
        yield "TRUE"
        yield "FALSE"


def offers(p,note,observations,used,excluded,extra):
    choices=suggest(p,note,observations,used)
    if extra:
        first=observations[0]
        new=[]
        for _,ix,s in locate(p,note,first["inputs"],first["observed"])[:12]:
            if not meta(s.text)[1]:
                continue
            for value in rules(s,observations):
                key=(ix,s.line,value)
                if key in used or value.lower()==s.text.lower():
                    continue
                ast=parse(value)
                if all(same(interpret(ast,o["inputs"]),o["expected"]) for o in observations):
                    new.append(dict(file=ix,line=s.line,value=value))
        # Prioritize a simpler alternative at the strongest site only after a failed attempt.
        if used and new:
            choices=new+choices
        else:
            choices=choices+new
    return [c for c in choices if (c["file"],c["line"]) not in excluded]


def conflict(action,bad):
    """The edit predicts the requested bit on the real failing input, but it was not observed."""
    try:
        y=interpret(parse(action["value"]),bad["inputs"])
        return same(y,bad["expected"]) and not same(y,bad["observed"])
    except (ValueError,KeyError,TypeError):
        return False


def episode(method,p,old,goals,note,dest):
    bad,n=discrepancy(next(iter(goals.values())))
    obs=[bad]
    events=[dict(type="baseline",shown=bad,checked=n)]
    used=set()
    exclude=set()
    for turn in range(1,9):
        opts=offers(p,note,obs,used,exclude,method=="extend")
        if not opts:
            events.append(dict(type="abstain",result="empty"))
            break
        a=opts[0]
        used.add((a["file"],a["line"],a["value"]))
        e=submit(p,old,goals,a,dest/str(turn))
        e.update(type="write",choices=len(opts))
        events.append(e)
        if e["result"]=="passed":
            break
        bad=e.get("bad")
        if bad:
            e["conflict"]=conflict(a,bad)
            if method!="continue" and e["conflict"]:
                exclude.add((a["file"],a["line"]))
            if bad["inputs"].keys()==obs[0]["inputs"].keys():
                obs.append(dict(inputs=bad["inputs"],expected=bad["expected"]))
    dest.mkdir(exist_ok=True,parents=True)
    write(dest/"events.json",events)
    return events


def relevance(t,p,note):
    checks=[]
    for target in t["accept"]:
        site=next(s for s in p.sites[target["file"]] if s.line==target["line"])
        from scripts.ticket_intake import workspace
        v=workspace(t)[-1][(str(target["file"])+".xml",target["line"])]
        shared=meta(site.text)[1].keys() & meta(v)[1].keys()
        checks.append(dict(operands=len(shared),mentioned=sum(n in note.lower() for n in shared)))
    return dict(matches=checks,strict=len(checks)==1 and checks[0]["mentioned"]>0,
                scalar=all(a["scalar"] for a in t["accept"]))


def generate(dest):
    rows=[]
    for name,folder in STUDIES.items():
        fixed=folder if name=="later" else EV/"70-repair"
        old_runs={row["id"]:row["runs"] for row in json.loads(gzip.decompress((fixed/"records.json.gz").read_bytes()))}
        for t in read(folder/"intake.json"):
            if t["reason"]!="admitted":
                continue
            p,old,g,text=project_for(t)
            uid=t["id"]
            runs={k:episode(k,p,old,g,text,dest/uid/k) for k in ARMS}
            orig=old_runs[uid]["preflight"]
            signature=lambda events:[(e.get("result"),e.get("digest"),e.get("bad")) for e in events]
            if signature(orig)!=signature(runs["continue"][:len(orig)]):
                raise ValueError("Does not recover fixed attempts "+uid)
            rows.append(dict(id=uid,study=name,runs=runs,quality=relevance(t,p,text)))
            print(uid,[len(v)-1 if v[-1]["result"]=="passed" else "-" for v in runs.values()])
    return rows


def summarize(rows):
    results={}
    for study in STUDIES:
        part=[r for r in rows if r["study"]==study]
        tags=dict(strict=[r["id"] for r in part if r["quality"]["strict"]],
                  scalar=[r["id"] for r in part if r["quality"]["scalar"]],
                  disjoint=[r["id"] for r in part if not r["quality"]["scalar"] and
                            not any(v["operands"] for v in r["quality"]["matches"])],
                  multiple=[r["id"] for r in part if len(r["quality"]["matches"])>1])
        methods={}
        for m in ARMS:
            runs={r["id"]:r["runs"][m][1:] for r in part}
            curve={}
            for limit in (1,2,4,8):
                events=[e for v in runs.values() for e in v[:limit]]
                passed=[i for i,v in runs.items() if v[:limit][-1]["result"]=="passed"]
                curve[str(limit)]=dict(passed=passed,attempts=len(events),writes=sum("digest" in e for e in events),
                                       conflicts=sum(bool(e.get("conflict")) for e in events),
                                       strict_hits=len(set(passed)&set(tags["strict"])))
            methods[m]=curve
        results[study]=dict(n=len(part),methods=methods,tags=tags)
    return results


def check(save=False,source=False):
    path=OUT/"records.json.gz"
    if save or source:
        with TemporaryDirectory() as tmp:
            data=generate(CACHE/"episodes/budget" if save else Path(tmp))
    else:
        data=json.loads(gzip.decompress(path.read_bytes()))
    report=summarize(data)
    if save:
        path.write_bytes(gzip.compress(dump(data).encode(),mtime=0))
        write(OUT/"report.json",report)
    if report!=read(OUT/"report.json") or gzip.decompress(path.read_bytes()).decode()!=dump(data):
        raise ValueError("Budget replay drift")
    for tag,r in report.items():
        print(tag,r["tags"])
        for m,curve in r["methods"].items():
            print(m,[(len(v["passed"]),v["writes"],v["strict_hits"]) for v in curve.values()])
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    check(a.save,a.source)
