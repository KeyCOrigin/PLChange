"""Matched routing under one or three attempts. Public events never contain source files."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import difflib
import gzip
import json

from plcbench.issue_st import check_patch,parse
from plcbench.router import Router,request
from plcbench.ticket_agent import Project,excerpt,decode,rule_edit,expression_only
from plcbench.workspace import ROOT,sha,dump,read,write
from scripts.ticket_intake import CACHE,EV,ROSTER,STAGES,workspace,issue,clean,tree

DESIGN=EV/"64-routing"
MODEL="deepseek"
MODES=("local","locate","write","agent")
POLICY=("plcbench/issue_st.py","plcbench/ticket_agent.py","plcbench/router.py","plcbench/workspace.py",
        "scripts/ticket_sources.py","scripts/ticket_intake.py","scripts/ticket_run.py",
        "evidence/61-protocol/roster.json","evidence/61-protocol/README.md","evidence/64-routing/design.md",
        "evidence/63-development/intake.json")


def pin():
    return {file:sha((ROOT/file).read_bytes()) for file in POLICY}


def assert_frozen():
    if read(DESIGN/"freeze.json")!=pin():
        raise ValueError("Policy drift")


class Session:
    def __init__(self,tag,router=None,existing=None,model=MODEL,unwrap=False):
        self.tag,self.router,self.model=tag,router,model
        self.unwrap=unwrap
        self.logs={} if existing is None else existing

    def ask(self,prompt,locate=False,sites=()):
        clean(prompt)
        key=sha(dump(request(self.model,prompt)).encode())
        if key not in self.logs:
            if self.router is None:
                raise ValueError(f"No cached decision {key}")
            res=self.router.call(self.model,prompt,self.tag)
            if res["request"]!=key:
                raise ValueError("Bad receipt")
            answer=res.get("answer","")
            action=decode(answer,["file"] if locate else ["line","value"])
            unwrapped=False
            if "value" in action:
                try:
                    if self.unwrap:
                        action,unwrapped=expression_only(action,sites)
                    else:
                        parse(action["value"])
                except ValueError:
                    action={}
            self.logs[key]=dict(action=action,response_sha=sha(answer.encode()),
                                **{k:v for k,v in res.items() if k not in ("answer","request")})
            if unwrapped:
                self.logs[key]["unwrapped"]=True
        return self.logs[key]["action"],key


def observe(event,signal):
    shown={k:v for k,v in event.items() if k in ("file","line","value")}
    shown["result"]="rejected"
    if signal=="witness" and "bad" in event:
        shown["bad"]=event["bad"]
    return shown


def episode(p,old,goals,text,mode,signal,session,out,reverse=False,turns=3,fixed=None):
    out.mkdir(parents=True,exist_ok=True)
    events,feedback=[],[]
    for turn in range(turns):
        e={"calls":[],"turn":turn+1}
        events.append(e)
        if fixed is not None:
            ix=fixed
        elif mode in ("locate","agent"):
            loc,key=session.ask(p.locator(text,feedback,reverse),True)
            ix=loc.get("file",-1)
            e["calls"].append(key)
        else:
            ix=p.rank(text,feedback)[0]
        e["file"]=ix
        if not 0<=ix<len(p.files):
            e["result"]="invalid_file"
        else:
            name=p.files[ix]
            if mode in ("write","agent"):
                act,key=session.ask(p.writer(ix,text,feedback,reverse),sites=p.sites[ix])
                e["calls"].append(key)
            else:
                act=rule_edit(p,ix,text,feedback)
            e.update(act)
            step=out/str(turn+1)
            step.mkdir(exist_ok=True)
            path=step/(str(ix)+".xml")
            if not act:
                e["result"]="invalid_edit"
            elif any((a["file"],a.get("line"),a.get("value"))==(ix,act["line"],act["value"])
                     for a in events[:-1]):
                e["result"]="repeated"
            else:
                original=old[name]
                (step/"before.xml").write_bytes(original)
                try:
                    result=check_patch(original,path,act["line"],act["value"],goals)
                except ValueError:
                    e["result"]="invalid_edit"
                else:
                    e["checked"]=result["checked"]
                    if result["bad"]:
                        e.update(result="failed",bad=result["bad"])
                    else:
                        e["result"]="passed"
                if path.exists():
                    e["digest"]=sha(path.read_bytes())
                    delta=difflib.unified_diff(original.decode().splitlines(True),
                        path.read_bytes().decode().splitlines(True),"before.xml",path.name,n=2)
                    (step/"patch.diff").write_bytes("".join(delta).encode())
        if e["result"]=="passed":
            break
        feedback.append(observe(e,signal))
    write(out/"events.json",events)
    return events


def project_for(t):
    files,old,goals,targets=workspace(t)
    if sha(dump({p:sha(old[p]) for p in files}).encode())!=t["manifest"]:
        raise ValueError("Project drift")
    return Project(files,old),old,goals,excerpt(clean(issue(t)))


def trial(t,router,saved,base,unwrap=False):
    p,old,goals,text=project_for(t)
    session=Session(t["id"],router,saved,unwrap=unwrap)
    rank=p.rank(text,[])
    data={"id":t["id"],"files":len(p.files),"truth":[p.files.index(f) for f in t["paths"]],
          "lexical":rank[:5],"runs":{}}
    loc,key=session.ask(p.locator(text,[]),True)
    data.update(locator=loc.get("file",-1),first_request=key)
    if t["reason"]=="admitted":
        for mode in MODES:
            for signal in ("binary","witness"):
                name=mode+"_"+signal
                events=episode(p,old,goals,text,mode,signal,session,base/t["id"]/name)
                data["runs"][name]=events
            if data["runs"][mode+"_binary"][0]!=data["runs"][mode+"_witness"][0]:
                raise ValueError("Feedback leaked to first proposal")
    data["logs"]=session.logs
    return data


def bill(records):
    logs=[log for r in records for log in r["logs"].values()]
    return dict(requests=len(logs),errors=dict(Counter(l["error"] for l in logs if "error" in l)),
                usd=str(sum(Decimal(str(l.get("cost",0))) for l in logs)),
                reserved_usd=str(sum(Decimal(l["charged"]) for l in logs if "error" in l)),
                providers=dict(Counter(l.get("provider") for l in logs if l.get("provider"))),
                prompt_tokens=sum(l.get("input",0) for l in logs),output_tokens=sum(l.get("output",0) for l in logs))


def stats(runs):
    attempts=[e for events in runs.values() for e in events]
    passed=[k for k,v in runs.items() if v[-1]["result"]=="passed"]
    return dict(n=len(runs),first=[k for k,v in runs.items() if v[0]["result"]=="passed"],
                by_two=sum(len(runs[k])<=2 for k in passed),passed=passed,
                failed=[k for k in runs if k not in passed],
                attempts=len(attempts),writes=sum("digest" in e for e in attempts),
                checked=sum(e.get("checked",0) for e in attempts),
                calls=sum(len(e["calls"]) for e in attempts),results=dict(Counter(e["result"] for e in attempts)))


def report(records):
    def location(rows):
        a={r["id"] for r in rows if r["lexical"][0] in r["truth"]}
        b={r["id"] for r in rows if r["locator"] in r["truth"]}
        return dict(n=len(rows),lexical=len(a),model=len(b),model_only=sorted(b-a),local_only=sorted(a-b),
                    lexical_top5=sum(bool(set(r["lexical"])&set(r["truth"])) for r in rows))
    groups={r["id"].rsplit("-",1)[0] for r in records}
    return dict(usage=bill(records),location=location(records),
                repos={g:location([r for r in records if r["id"].rsplit("-",1)[0]==g]) for g in sorted(groups)},
                methods={k:stats({r["id"]:r["runs"][k] for r in records if k in r["runs"]})
                         for k in sorted({name for r in records for name in r["runs"]})})


def save_check(out,records,live,extras=()):
    path=out/"records.json.gz"
    summary=report(records)
    files=[path,out/"report.json",*extras]
    if live:
        path.write_bytes(gzip.compress(dump(records).encode(),mtime=0))
        write(out/"report.json",summary)
    receipt={p.name:sha(p.read_bytes()) for p in files}
    if live:
        write(out/"seal.json",receipt)
    if (receipt!=read(out/"seal.json") or summary!=read(out/"report.json")
            or dump(records)!=gzip.decompress(path.read_bytes()).decode()):
        raise ValueError("Trial changed")
    print(summary["location"],summary["usage"])
    for name,v in summary["methods"].items():
        print(name,len(v["first"]),v["by_two"],len(v["passed"]),v["attempts"],v["calls"])
    return summary


def run(split,live=False):
    if split=="first":
        assert_frozen()
    out=STAGES[split]
    if live and (out/"seal.json").exists():
        raise FileExistsError("Already sealed")
    tasks=[t for t in read(out/"intake.json") if t["reason"] in ("admitted","locate_only")]
    stored={} if live else {r["id"]:r["logs"] for r in json.loads(gzip.decompress((out/"records.json.gz").read_bytes()))}
    router=Router(CACHE/"ledger","0.90") if live else None
    with TemporaryDirectory() as d:
        base=CACHE/"episodes"/split if live else Path(d)/split
        def evaluate(t):
            item=trial(t,router,stored.get(t["id"]),base,unwrap=split=="first")
            if live:
                print(t["id"],len(item["logs"]),flush=True)
            return item
        with ThreadPoolExecutor(3) as pool:
            records=list(pool.map(evaluate,tasks))
    return save_check(out,records,live,(out/"intake.json",out/"census.json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split",choices=STAGES)
    parser.add_argument("--live",action="store_true")
    opts=parser.parse_args()
    run(opts.split,opts.live)
