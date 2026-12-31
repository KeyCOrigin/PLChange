"""Exp47: a new wording cohort with explicit base configurations. Read-only replay by default."""
import argparse
from collections import Counter
from functools import lru_cache

from plcbench.deltas import fields, directive, patch
from plcbench.tickets import CODES, FIELDS
from plcbench.timing import episode
from plcbench.workspace import ROOT, dump, read, sha, write
from scripts.adaptive_xml import archive
from scripts.evaluate_intent import totals, comparison
from scripts.format_stress import collect

OUT = ROOT/"evidence/47-deltas"
DATA = ROOT/"fixtures/timing/deltas.tsv"
METHODS = ("base","no_text","rule","none","low")
BUDGETS = (1,2,4,6)
SOURCES = ("plcbench/deltas.py","scripts/delta_study.py","scripts/format_stress.py",
           "evidence/47-deltas/design.md","evidence/43-first/freeze.json")


def samples():
    rows, single, pairs = [], Counter(), set()
    for i,line in enumerate(DATA.read_text(encoding="utf-8").splitlines()):
        old, new, note = line.split("\t")
        changes = [k for k,x,y in zip(FIELDS,old,new,strict=True) if x != y]
        if (not changes or (old,new) in pairs or new not in CODES or new in note or not note
                or (i<12) != (len(changes)==1)):
            raise ValueError("Invalid split, transition or label in task")
        pairs.add((old,new))
        if len(changes)==1:
            single.update(changes)
        for form, text in [("explicit",directive(old,new)), ("narrative",note)]:
            message = ("原配置为"+dump(fields(old))+"。依据下列变更修改，未要求变更的字段保持原值。"
                       "返回修改后的完整配置。\n"+text)
            rows.append(dict(id=sha(message.encode())[:16],text=message,note=text,old=old,target=new,
                             changes=changes,form=form))
    if single != Counter(dict.fromkeys(FIELDS,3)) or len(rows)!=48 or len({t["id"] for t in rows})!=48:
        raise ValueError("Delta roster changed")
    return rows


def jobs(tasks):
    work = []
    for i in range(0,len(tasks),2):
        batch = [(dict(id=t["id"],text=t["text"]), "fields-"+arm)
                 for t in tasks[i:i+2] for arm in ("none","low")]
        offset = (i//2)%4
        work.extend(batch[offset:]+batch[:offset])
    return work


def registry():
    old = read(ROOT/"evidence/43-first/freeze.json")
    if any(sha((ROOT/p).read_bytes()) != digest for p,digest in old.items()):
        raise ValueError("Timing protocol changed")
    return {p:sha((ROOT/p).read_bytes()) for p in (*SOURCES,str(DATA.relative_to(ROOT)))}


def register():
    samples()
    if (OUT/"freeze.json").exists() or (OUT/"responses.json").exists():
        raise FileExistsError("Already locked")
    write(OUT/"freeze.json",registry())


def score(subset, runs, receipts):
    ids = {t["id"] for t in subset}
    results, correct = {}, {}
    for method in METHODS:
        records = [r for r in runs if r["id"] in ids and r["method"]==method]
        first = {r["id"] for r in records if r["episodes"][0]["passed"]}
        correct[method] = first
        unchanged, missed, wrong = Counter(), Counter(), Counter()
        for r in records:
            if not r["prior"]:
                continue
            for field,a,b,c in zip(FIELDS,r["old"],r["target"],r["prior"],strict=True):
                if b != c:
                    category = unchanged if a==b else missed if a==c else wrong
                    category[field]+=1
        results[method] = dict(passed=[sum(r["episodes"][i]["passed"] for r in records)
                                       for i in range(len(BUDGETS))],
                               writes=[sum(r["episodes"][i]["writes"] for r in records)
                                       for i in range(len(BUDGETS))],
                               probes=[sum(r["episodes"][i]["probes"] for r in records)
                                       for i in range(len(BUDGETS))],
                               first_errors=sorted(ids-first), unnecessary=dict(unchanged),
                               missed=dict(missed), wrong_replacement=dict(wrong))
        if method in ("low","none"):
            results[method]["usage"] = totals([receipts[k,method] for k in sorted(ids)])
    return dict(n=len(ids), methods=results,
                pairs={a+"_vs_"+b:comparison(ids,correct[a],correct[b])
                       for a,b in [("low","none"),("low","rule"),("none","rule")]})


def check(live=False):
    if registry() != read(OUT/"freeze.json"):
        raise ValueError("Protocol or input drift")
    if live and (OUT/"seal.json").exists():
        raise ValueError("First run closed")
    tasks = samples()
    responses = collect(live, folder=OUT, work=jobs(tasks))
    receipts = {(r["id"], r["arm"].split("-")[1]):r for r in responses}
    runs = []

    @lru_cache(None)
    def replay(target, prior, steps):
        return episode(target,prior,strategy="partition",steps=steps)

    for t in tasks:
        k = t["id"]
        priors = dict(base=t["old"], no_text="", rule=patch(t["old"],t["note"]),
                      none=receipts[k,"none"].get("code"), low=receipts[k,"low"].get("code"))
        for method, prior in priors.items():
            trials = [replay(t["target"],prior,n) for n in BUDGETS]
            runs.append(dict(id=k,method=method,prior=prior,old=t["old"],target=t["target"],episodes=trials))
    report = {}
    for form in ("explicit","narrative"):
        cohort = [t for t in tasks if t["form"]==form]
        for group,subset in [("all",cohort),("single",cohort[:12]),("multiple",cohort[12:])]:
            name = form+"_"+group
            report[name] = score(subset, runs, receipts)
            print(name,{k:r["passed"] for k,r in report[name]["methods"].items()})
    archive(OUT/"episodes.json.gz",dump(runs).encode(),live)
    if live:
        write(OUT/"report.json", report)
    if read(OUT/"report.json") != report:
        raise ValueError("Scores changed")
    seal = {p:sha((OUT/p).read_bytes()) for p in ("freeze.json","responses.json","episodes.json.gz","report.json")}
    if live:
        write(OUT/"seal.json",seal)
    if seal != read(OUT/"seal.json"):
        raise ValueError("Evidence changed")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    flags = p.add_mutually_exclusive_group()
    flags.add_argument("--freeze",action="store_true")
    flags.add_argument("--live",action="store_true")
    a = p.parse_args()
    if a.freeze:
        register()
    else:
        check(a.live)
