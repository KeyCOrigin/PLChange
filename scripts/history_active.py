"""Exp57: replay real cases, then separately rotate all reachable synthetic targets."""
import argparse
import gzip
from statistics import mean

from plcbench.active_history import SCHEDULES,Verifier,execute,handoff,planner
from plcbench.delegate import problem
from plcbench.workspace import dump,read,write
from scripts.history_run import DEST,EV,data,load_pair,note,outcome

OUT = EV/"57-active"


def measure(rows):
    return dict(n=len(rows),passed=sum(outcome(r) for r in rows),
                first=sum(r["events"][0]["status"]=="verified" for r in rows),
                writes=sum(r["writes"] for r in rows),checked=sum(r["checked"] for r in rows),
                probes=sum(r["probes"] for r in rows),calls=sum(r["model"] for r in rows))


def check(save=False):
    real,synthetic = [],[]
    for t,record in zip(read(DEST["first"]/"tasks.json"),data("first"),strict=True):
        raw,sites,goal = load_pair("first",t)
        p = problem(sites,note(t))
        choose = planner(p)
        opening = record["runs"]["reader"]["events"][0]["action"]
        for method in ("rule","reader","selective"):
            use = method=="reader" or (method=="selective" and handoff(p))
            for mode in SCHEDULES:
                r = execute(raw,p,Verifier(goal),choose,mode,opening if use else None)
                if mode=="forward":
                    expected = record["runs"]["reader" if use else "rule"]
                    if (r["status"]!=expected["status"] or
                            [(e["action"],e["status"]) for e in r["events"]]!=
                            [(e["action"],e["status"]) for e in expected["events"]]):
                        raise ValueError("Unmatched controller")
                real.append(dict(id=t["id"],method=method,**r))
        # Keep exactly one target per behavior, never reuse its old natural-language label.
        blind = problem(sites,"")
        order = planner(blind)
        for k,goal in enumerate(dict.fromkeys(blind.tables)):
            for mode in SCHEDULES:
                r = execute(raw,blind,Verifier(goal),order,mode)
                synthetic.append(dict(id=t["id"],behavior=k,**r))
    report = dict(actual={},synthetic={})
    for mode in SCHEDULES:
        scores = {}
        for m in ("rule","reader","selective"):
            rs = [r for r in real if r["mode"]==mode and r["method"]==m]
            scores[m] = dict(**measure(rs),failed=[r["id"] for r in rs if not outcome(r)],
                             delegated=[r["id"] for r in rs if r["model"]])
            print(mode,m,*(scores[m][v] for v in ("passed","writes","probes","checked","calls")))
        report["actual"][mode] = scores
        rows = [r for r in synthetic if r["mode"]==mode]
        by_id = {i:measure([r for r in rows if r["id"]==i]) for i in sorted({r["id"] for r in rows})}
        rates = [r["passed"]/r["n"] for r in by_id.values()]
        report["synthetic"][mode] = dict(**measure(rows),per_window=by_id,
            macro=round(mean(rates),6),minimum=round(min(rates),6))
        print(mode,measure(rows),round(mean(rates),4),round(min(rates),4))
    for filename,group in [("actual",real),("synthetic",synthetic)]:
        path = OUT/(filename+".json.gz")
        payload = dump(group).encode()
        if save:
            path.write_bytes(gzip.compress(payload,mtime=0))
        if gzip.decompress(path.read_bytes())!=payload:
            raise ValueError("Active trace drift")
    if save:
        write(OUT/"report.json",report)
    if read(OUT/"report.json")!=report:
        raise ValueError("Active summary drift")
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
