"""Rule-first handoff controls; reuse the exact matched request in each trial."""
import argparse
import gzip
import json
from collections import Counter

from plcbench.delegate import problem, run
from plcbench.router import Router
from plcbench.workspace import read,write,dump,sha
from scripts.history_intake import BASE, EV, STAGES, load_pair
from scripts.history_run import DEST, Session, data, fingerprint, note, outcome, totals

EXTRA = ("after","once","hard")


def replay(split):
    return json.loads(gzip.decompress((DEST[split]/"after/runs.json.gz").read_bytes()))


def generate(split,t,initial,router=None,saved=None):
    raw,sites,goal = load_pair(split,t)
    p = problem(sites,note(t))
    sess = Session(split,t["id"],router,saved)
    sess.logs.update(initial["logs"])
    arms = {}
    for m in EXTRA:
        arms[m] = run(raw,p,goal,m,sess)
        if dump(arms[m]["events"][0])!=dump(initial["runs"]["rule"]["events"][0]):
            raise ValueError("Different initial edit")
    return dict(id=t["id"],runs=arms,
                additional={k:v for k,v in sess.logs.items() if k not in initial["logs"]})


def combined(split):
    all_rows = data(split)
    for r,e in zip(all_rows,replay(split),strict=True):
        if r["id"]!=e["id"] or set(r["logs"])&set(e["additional"]):
            raise ValueError("Unmatched or duplicate receipt")
        r["logs"].update(e["additional"])
        r["runs"].update(e["runs"])
    return all_rows


def check(split,live=False):
    folder = DEST[split]/"after"
    if split=="first" and read(DEST["dev"]/"freeze.json")!=fingerprint():
        raise ValueError("Freeze drift")
    if live and (folder/"seal.json").exists():
        raise ValueError("Already sealed")
    tasks = read(EV/STAGES[split]/"tasks.json")
    original = data(split)
    if live:
        folder.mkdir(exist_ok=True)
        router = Router(BASE/"router","0.25")
        rows = []
        for t,base in zip(tasks,original,strict=True):
            r = generate(split,t,base,router)
            rows.append(r)
            print(t["id"],len(r["additional"]),flush=True)
            if sum("error" in v for u in rows for v in u["additional"].values())>=3:
                raise RuntimeError("Check provider")
        (folder/"runs.json.gz").write_bytes(gzip.compress(dump(rows).encode(),mtime=0))
    saved = replay(split)
    results = [generate(split,t,base,saved=r["additional"]) for t,base,r in zip(tasks,original,saved,strict=True)]
    if dump(results)!=dump(saved):
        raise ValueError("After-error replay changed")
    all_rows = combined(split)
    report = dict(extra_usage=totals([r for e in saved for r in e["additional"].values()]),
                  combined_usage=totals([v for a in all_rows for v in a["logs"].values()]))
    base = {r["id"] for r in original if outcome(r["runs"]["rule"])}
    for m in EXTRA:
        trials = [r["runs"][m] for r in all_rows]
        solved = {r["id"] for r in all_rows if outcome(r["runs"][m])}
        receipts = [r["logs"][e["request"]] for r in all_rows for e in r["runs"][m]["events"] if "request" in e]
        report[m] = dict(passed=len(solved),writes=sum(r["writes"] for r in trials),
                         probes=sum(r["probes"] for r in trials),gained=sorted(solved-base),
                         lost=sorted(base-solved),usage=totals(receipts),
                         outcomes=dict(Counter(e["status"] for r in trials for e in r["events"])))
        print(m,len(solved),len(receipts),report[m]["writes"])
    if live:
        write(folder/"report.json",report)
    seal = {path:sha((folder/path).read_bytes()) for path in ("report.json","runs.json.gz")}
    if live:
        write(folder/"seal.json",seal)
    if report!=read(folder/"report.json") or seal!=read(folder/"seal.json"):
        raise ValueError("Changed handoff results")
    print("combined",report["combined_usage"])
    return report


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("split",choices=DEST)
    p.add_argument("--live",action="store_true")
    args=p.parse_args()
    check(args.split,args.live)
