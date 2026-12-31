"""Replay a historical PLC edit or evaluate a local before/reference pair in a new directory."""
import argparse
import difflib
import gzip
import json
from pathlib import Path

from plcbench.active_history import Verifier,execute,handoff
from plcbench.delegate import METHODS,problem,run,describe
from plcbench.history import WIDTH,window,outputs,parse_atom,catalog,scan
from plcbench.router import Router
from plcbench.workspace import dump,read,write,sha
from scripts.history_after import EXTRA,combined
from scripts.history_intake import BASE,EV,STAGES,STORE,key,load_pair
from scripts.history_resolution import representative
from scripts.history_run import Session,note,totals

GROUPS = dict(STAGES,next="59-transfer")
OPTIONS = (*METHODS,*EXTRA,"compact","selective")


def catalog_rows():
    for split,folder in GROUPS.items():
        for t in read(EV/folder/"tasks.json"):
            yield split,t


def find(prefix):
    matches = [(split,t) for split,t in catalog_rows() if t["id"].startswith(prefix)]
    if len(matches)!=1:
        raise ValueError("Use a unique task prefix from --list")
    return matches[0]


def reference(old,child,kind,index):
    """Check one public block against the corresponding block in a user-supplied reference."""
    if kind not in WIDTH or index<0:
        raise ValueError("Unknown block")
    sites = window(old,kind,index)
    other = window(child,kind,index)
    if not sites or len(sites)!=len(other) or any(key(a)!=key(b) for a,b in zip(sites,other)):
        raise ValueError("Reference changed the selected statement contexts")
    changed = [i for i,(a,b) in enumerate(zip(sites,other))
               if parse_atom(a["old"],kind)!=parse_atom(b["old"],kind)]
    if len(changed)!=1 or not any(i==changed[0] and parse_atom(v,kind)==parse_atom(other[i]["old"],kind)
                                  for i,v in catalog(sites)):
        raise ValueError("Require exactly one reachable local change")
    goal = tuple(outputs(a["old"],kind,b["old"]) for a,b in zip(sites,other))
    return sites,goal


def replay(old,sites,goal,text,method,output,session,*,transfer=False):
    p = problem(sites,text)
    if transfer or method in ("compact","selective"):
        opening = None
        if method=="reader" or (method=="selective" and handoff(p)):
            opening,_ = session(describe(p,list(range(len(p.actions))),[],[],5,3))
        mode = "forward" if method=="rule" else "compact"
        trace = execute(old,p,Verifier(goal),representative(p),mode,opening,export=output)
    else:
        trace = run(old,p,goal,method,session,export=output)
    write(output/"input.json",dict(change=text,sites=sites,options=p.actions,rule_scores=p.scores))
    write(output/"trace.json",trace)
    write(output/"receipts.json",session.logs)
    for e in trace["events"]:
        if "version" not in e:
            continue
        version = "v"+str(e["version"])
        edited = (output/(version+".xml")).read_bytes()
        if sha(edited)!=e["digest"]:
            raise ValueError("Exported version changed")
        diff = difflib.unified_diff(old.decode().splitlines(True),edited.decode().splitlines(True),
                                    "v0.xml",version+".xml",n=1)
        (output/(version+".diff")).write_text("".join(diff),encoding="utf-8")
    return trace


def export(prefix,method,output):
    split,t = find(prefix)
    old,sites,goal = load_pair(split,t)
    if split=="next":
        stored = json.loads(gzip.decompress((EV/GROUPS[split]/"runs.json.gz").read_bytes()))
        if method not in ("rule","compact","reader","selective"):
            raise ValueError("Second intake has rule, compact, reader and selective only")
    else:
        stored = combined(split)
    row, = [r for r in stored if r["id"]==t["id"]]
    session = Session(split,t["id"],saved=row["logs"])
    trace = replay(old,sites,goal,note(t),method,output,session,transfer=split=="next")
    source = STORE/split/t["id"]
    for path in source.glob("LICENSE*"):
        (output/path.name).write_bytes(path.read_bytes())
    if split!="next" and method in (*METHODS,*EXTRA) and dump(trace)!=dump(row["runs"][method]):
        raise ValueError("Different historical episode")
    if split=="next":
        key = "forward" if method=="rule" else method
        if dump(trace)!=dump(row["runs"][key]):
            raise ValueError("Different transfer episode")
    write(output/"source.json",t)
    write(output/"summary.json",dict(task=t["id"],method=method,verification="local statement window",
                                   status=trace["status"],writes=trace["writes"],probes=trace["probes"],
                                   replayed=totals(list(session.logs.values()))))
    return trace


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--list",action="store_true")
    group.add_argument("--task")
    group.add_argument("--inspect",type=Path)
    group.add_argument("--before",type=Path)
    p.add_argument("--reference",type=Path)
    p.add_argument("--change")
    p.add_argument("--kind",choices=WIDTH,default="bool")
    p.add_argument("--window",type=int,default=0)
    p.add_argument("--method",choices=OPTIONS,default="compact")
    p.add_argument("--out",type=Path)
    p.add_argument("--live",action="store_true",help="Opt in to transmitting the local note and window to OpenRouter")
    a = p.parse_args()
    if a.list:
        for split,t in catalog_rows():
            print(split,t["id"],t["kind"],t["block"],t["repo"],note(t)[:90])
        return
    if a.inspect:
        seen = dict.fromkeys(WIDTH,0)
        for s in scan(a.inspect.read_bytes()):
            k = s["kind"]
            print(k,seen[k]//WIDTH[k],s["line"],s["prefix"]+s["old"]+s["suffix"])
            seen[k]+=1
        return
    if a.out is None or a.out.exists():
        p.error("Give a new --out directory")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.task:
        if a.live:
            p.error("Recorded tasks use saved model responses")
        trace = export(a.task,a.method,a.out)
    else:
        if not a.change or not a.reference:
            p.error("For a new local task use --before, --reference and --change")
        old = a.before.read_bytes()
        sites,goal = reference(old,a.reference.read_bytes(),a.kind,a.window)
        if a.method not in ("order","rule","compact") and not a.live:
            p.error("Use --live to allow a model on new inputs, or choose a local policy")
        router = Router(BASE/"user-requests","0.05") if a.live else None
        session = Session("local",sha(old),router)
        trace = replay(old,sites,goal,a.change,a.method,a.out,session)
    print(trace["status"],trace["writes"],"writes",trace["probes"],"probes")
    for e in trace["events"]:
        print(e["turn"],e["actor"],e["status"],e.get("stimulus",""),e.get("required",""))


if __name__=="__main__":
    main()
