"""Paired first edits from identical old-source retrieval, with only old operands revealed."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.ticket_repair import meta
from scripts.ticket_crosscheck import pack, unpack
from scripts.ticket_gap import cases
from scripts.ticket_methods import choose
from scripts.ticket_perturb import mask
from scripts.ticket_repair import discrepancy, submit
from scripts.ticket_run import (EV,CACHE,Session,Router,bill,project_for,dump,sha,read,write)
from plcbench.router import request

OUT=EV/"79-redacted"
MODELS=("deepseek","qwen")


def packets(p,old,text,shown):
    first=choose(p,old,text,[shown],[],True)[0]
    ix=first["file"]
    prompt=p.writer(ix,text,[dict(result="original failed",bad=shown)])
    head,wire=prompt.rsplit("\n",1)
    data=json.loads(wire)
    data["issue"]=""
    return ix,{"note":prompt,"empty":head+"\n"+dump(data)},sha(dump(data["rows"]).encode())


def trial(index,t,split,prev,router,stored,base):
    uid=t["id"]
    p,old,g,text=project_for(t)
    (file,line),goal=next(iter(g.items()))
    known=meta(next(s for s in p.sites[int(file[:-4])] if s.line==line).text)[1]
    shown=mask("old_operands",known,discrepancy(goal)[0])
    if shown!=prev["ablations"]["old_operands"][0]["shown"]:
        raise ValueError("Redaction mismatch")
    ix,prompts,signature=packets(p,old,text,shown)
    result=dict(id=uid,split=split,file=ix,shown=shown,row_sha=signature,scalar=not goal["variables"],
                extra=bool(prev["new_inputs"]),logs={},runs={"local":prev["ablations"]["old_operands"][1:]})
    arms=[(m,a) for m in MODELS for a in prompts]
    for model,arm in arms[index%4:]+arms[:index%4]:
        key=model+"_"+arm
        session=Session("masked/"+uid,router,stored,model=model,unwrap=True)
        act,req=session.ask(prompts[arm],sites=p.sites[ix])
        result["logs"][req]=session.logs[req]
        out=base/uid/key
        e=submit(p,old,g,dict(act,file=ix),out/"1")
        e["request"]=req
        events=[e]
        if e["result"]!="passed":
            obs=[shown]
            if e.get("bad"):
                redacted=mask("old_operands",known,e["bad"])
                e["shown"]=redacted
                if redacted["inputs"].keys()==shown["inputs"].keys():
                    obs.append(dict(inputs=redacted["inputs"],expected=redacted["expected"]))
            used=[(ix,act["line"],act["value"])] if act else []
            choices=choose(p,old,text,obs,used,True)
            if choices:
                events.append(submit(p,old,g,choices[0],out/"2"))
            else:
                events.append(dict(result="empty"))
        out.mkdir(exist_ok=True,parents=True)
        write(out/"events.json",events)
        result["runs"][key]=events
    if router:
        print(uid,[k for k,v in result["runs"].items() if v[-1]["result"]=="passed"],flush=True)
    return result


def summarize(rows):
    results={}
    for group,block in (("original",[r for r in rows if r["split"]=="original"]),
                        ("later",[r for r in rows if r["split"]=="later"]),
                        ("changed_operands",[r for r in rows if r["extra"]]),
                        ("constant",[r for r in rows if r["scalar"]])):
        result={}
        for k in block[0]["runs"]:
            def accepted(arm,index):
                return {r["id"] for r in block if r["runs"][arm][index]["result"]=="passed"}
            actual=accepted(k,-1)
            local=accepted("local",-1)
            result[k]=dict(n=len(block),first=sorted(accepted(k,0)),passed=sorted(actual),
                           gained=sorted(actual-local),lost=sorted(local-actual))
        results[group]=result
    return dict(groups=results,usage=bill(rows))


def check(live=False,source=False):
    path=OUT/"records.json.gz"
    if live and path.exists():
        raise ValueError("Already recorded")
    records=[] if live else unpack(path)
    prev={r["id"]:r for r in unpack(EV/"78-stress/records.json.gz")["real"]}
    if source or live:
        saved={r["id"]:r["logs"] for r in records}
        router=Router(CACHE/"masked79-ledger","0.35") if live else None
        with TemporaryDirectory() as tmp:
            base=CACHE/"episodes/masked79" if live else Path(tmp)
            def one(item):
                i,(s,t)=item
                return trial(i,t,s,prev[t["id"]],router,saved.get(t["id"]),base)
            with ThreadPoolExecutor(4) as pool:
                records=list(pool.map(one,enumerate(cases())))
    if {r["id"] for r in records}!=set(prev):
        raise ValueError("Changed population")
    for r in records:
        if (len(r["logs"])!=4 or r["runs"]["local"]!=prev[r["id"]]["ablations"]["old_operands"][1:]
                or set(prev[r["id"]]["new_inputs"])&set(r["shown"]["inputs"])):
            raise ValueError("Bad controls")
    report=summarize(records)
    if live:
        pack(path,records)
        write(OUT/"report.json",report)
    if dump(unpack(path))!=dump(records) or report!=read(OUT/"report.json"):
        raise ValueError("Redacted trial drift")
    for name,part in report["groups"].items():
        print(name,{k:(len(v["first"]),len(v["passed"])) for k,v in part.items()})
    print(report["usage"])
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--source",action="store_true")
    args=parser.parse_args()
    check(args.live,args.source)
