"""Same-file repeat disambiguation. Counterexample and write costs match the frozen trial."""
from collections import Counter
import argparse
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.ticket_context import intervals, order
from plcbench.ticket_repair import suggest
from scripts.ticket_crosscheck import pack, unpack
from scripts.ticket_gap import cases, history, evidence
from scripts.ticket_run import CACHE, EV, project_for, read, write, dump
from scripts.ticket_repair import discrepancy, submit

OUT=EV/"77-repair"
MODES=("baseline","methods","no_methods","no_text")


def strip_methods(old,text):
    labels={s.lower() for buf in old.values() for a,b,s in intervals(buf)}
    return re.sub(r"(?<!\w)[a-zA-Z_]\w*(?!\w)",lambda m:" " if m.group().lower() in labels else m.group(),text)


def choose(p,old,text,observations,used,context):
    original=suggest(p,text,observations,used)
    return order(p,old,original,text) if context else original


def run(p,old,goals,text,dest,mode="methods",initial=None,limit=2,release=None):
    if mode=="no_text":
        text=""
    if mode=="no_methods":
        text=strip_methods(old,text)
    bad,checked=initial or discrepancy(next(iter(goals.values())))
    if release:
        bad=release(bad)
    observations=[bad]
    events=[dict(type="baseline",shown=bad,checked=checked)]
    used=set()
    for step in range(1,limit+1):
        options=choose(p,old,text,observations,used,mode!="baseline")
        if not options:
            events.append(dict(type="abstain",result="empty"))
            break
        action=options[0]
        used.add((action["file"],action["line"],action["value"]))
        e=submit(p,old,goals,action,dest/str(step+1))
        e.update(type="write",options=len(options),calls=0,requests=[])
        events.append(e)
        if e["result"]=="passed":
            break
        b=e.get("bad")
        if release and b:
            b=release(b)
            e["shown"]=b
        if b and b["inputs"].keys()==bad["inputs"].keys():
            observations.append({k:b[k] for k in ("inputs","expected") if k in b})
    dest.mkdir(exist_ok=True,parents=True)
    write(dest/"events.json",events)
    return events


def generate(dest):
    rows=[]
    previous={s:history(s) for s in ("original","later")}
    qc={r["id"]:r for r in read(EV/"76-scope/alignment.json")}
    for split,t in cases():
        uid=t["id"]
        p,old,goals,text=project_for(t)
        runs={m:run(p,old,goals,text,dest/uid/m,m) for m in MODES}
        if evidence(runs["baseline"])!=evidence(previous[split][uid]):
            raise ValueError("Budget mismatch")
        rows.append(dict(split=split,id=uid,runs=runs,review=qc[uid]["ambiguous"]))
    return rows


def summarize(rows):
    metrics={}
    for split in ("original","later"):
        block=[r for r in rows if r["split"]==split]
        passed=lambda m:{r["id"] for r in block if r["runs"][m][-1]["result"]=="passed"}
        base=passed("baseline")
        data={}
        for mode in MODES:
            ok=passed(mode)
            events=[e for r in block for e in r["runs"][mode]]
            data[mode]=dict(n=len(block),passed=sorted(ok),lost=sorted(base-ok),gained=sorted(ok-base),
                            writes=sum("digest" in e for e in events),checks=sum(e.get("checked",0) for e in events),
                            one_write=sum(len(r["runs"][mode])==2 and r["id"] in ok for r in block))
        metrics[split]=data
    return metrics


def check(source=False,save=False):
    path=OUT/"records.json.gz"
    if source or save:
        with TemporaryDirectory() as tmp:
            rows=generate(CACHE/"episodes/methods" if save else Path(tmp))
    else:
        rows=unpack(path)
    report=summarize(rows)
    if save:
        pack(path,rows)
        write(OUT/"report.json",report)
    if dump(unpack(path))!=dump(rows) or report!=read(OUT/"report.json"):
        raise ValueError("Methods changed")
    for s,m in report.items():
        print(s,{k:(len(v["passed"]),v["one_write"],v["writes"]) for k,v in m.items()})
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    check(a.source,a.save)
