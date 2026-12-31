"""Exp40+ offline verification for frozen decision records, never calls an API."""
import argparse
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from itertools import product
from statistics import median

from plcbench.tickets import CODES, FIELDS, canonical, tickets, language_rule, retrieval
from plcbench.timing import verify, episode, timeline, expected
from plcbench.workspace import ROOT, dump, read, write
from scripts.adaptive_xml import archive
from scripts.intent_calls import BATCH, ROUTES, bundle

METHODS = ("no_text", "bigram", "rule", *ROUTES, "dispatch",
           "no_text_partition", "rule_partition", "low_partition")
STYLES = ("explicit", "narrative")


def predictions(text, responses):
    """No style labels or target codes are supplied to the dispatch rule."""
    known = {canonical(k): k for k in CODES}
    answers = {name: row.get("code") for name, row in responses.items()}
    return dict(no_text="", bigram=retrieval(text), rule=language_rule(text), **answers,
                dispatch=known.get(text, answers["deepseek-low"]), no_text_partition="",
                rule_partition=language_rule(text), low_partition=answers["deepseek-low"])


def exhaustive():
    counts = Counter()
    for a, b in product(CODES, repeat=2):
        for cold in (False, True):
            proof = verify(a, b, cold)
            ok = a[:3] == b[:3] if cold else a == b
            if proof["ok"] != ok:
                raise ValueError("Unexpected equivalence class")
            counts[("cold" if cold else "switch")+("_pass" if ok else "_fail")] += 1
            if not ok:
                word = proof["trace"]
                for code, field in [(a, "got"), (b, "want")]:
                    if not (expected(code,word) == timeline(code,word)[-1] == proof[field]):
                        raise ValueError("Divergent witness")
    return dict(counts)


def totals(rows):
    actual = [r["reasoning_tokens"] for r in rows if r.get("reasoning_tokens") is not None]
    return dict(calls=len(rows), providers=dict(Counter(r.get("provider","unknown") for r in rows)),
                finish=dict(Counter(r.get("finish","error") for r in rows)),
                errors=[r["id"] for r in rows if r.get("error")],
                invalid=[r["id"] for r in rows if not r.get("code")],
                input=sum(r.get("input",0) for r in rows), output=sum(r.get("output",0) for r in rows),
                reasoning=sum(actual), missing_usage=len(rows)-len(actual),
                median_ms=median([r["ms"] for r in rows]) if rows else 0,
                usd=str(sum((Decimal(r.get("usd","0")) for r in rows), Decimal(0))))


def comparison(ids, correct, other):
    return dict(both=sorted(ids & correct & other), won=sorted((ids & correct)-other),
                lost=sorted((ids & other)-correct), neither=sorted(ids-correct-other))


def summary(tasks, responses, outcomes):
    rows = {}
    for style in STYLES:
        cohort = [t for t in tasks if t["style"]==style]
        ids = {t["id"] for t in cohort}
        accepted = {}
        stats = {}
        for name in METHODS:
            group = [r for r in outcomes if r["id"] in ids and r["method"]==name]
            first = {r["id"] for r in group if r["by_step"][0]}
            accepted[name] = first
            trajectory = [r["full"] for r in group]
            field_errors = Counter(field for r in group if r["prior"] in CODES
                                   for field,x,y in zip(FIELDS,r["prior"],r["target"]) if x!=y)
            stats[name] = dict(n=len(group), budget=[sum(r["by_step"][j] for r in group) for j in range(6)],
                               field_errors=dict(field_errors), initial_failures=sorted(ids-first),
                               writes=sum(r["writes"] for r in trajectory), probes=sum(r["probes"] for r in trajectory),
                               observed_ticks=sum(r["observed_ticks"] for r in trajectory),
                               verification_transitions=sum(e.get("proof",{}).get("tested",0)
                                                            for r in trajectory for e in r["events"]))
        low = accepted["deepseek-low"]
        matched = {k for k in ids if responses[k]["deepseek-low"].get("provider")
                   and responses[k]["deepseek-low"]["provider"] == responses[k]["deepseek-none"].get("provider")}
        valid = {k for k in ids if all(responses[k][name].get("code") for name in ("deepseek-low","deepseek-none"))}
        by_route = {name:totals([responses[k][name] for k in sorted(ids)]) for name in ROUTES}
        rows[style] = dict(methods=stats, routes=by_route, low_vs_rule=comparison(ids,low,accepted["rule"]),
                           low_vs_none=comparison(ids,low,accepted["deepseek-none"]),
                           same_provider=comparison(matched,low,accepted["deepseek-none"]),
                           both_valid=comparison(valid,low,accepted["deepseek-none"]),
                           qwen_vs_rule=comparison(ids,accepted["qwen-none"],accepted["rule"]))
    return rows


def evaluate(split, save=False):
    folder = ROOT/"evidence"/BATCH[split]
    tasks = tickets(split)
    responses = {t["id"]: {} for t in tasks}
    for record in bundle(split,tasks,folder):
        responses[record["id"]][record["route"]] = record
    outcomes = []
    @lru_cache(None)
    def replay(code, prior, steps, planner):
        return episode(code,prior=prior,steps=steps,strategy=planner)
    for task in tasks:
        key, truth = task["id"], task["target"]
        for method, prior in predictions(task["text"],responses[key]).items():
            planner = "partition" if method.endswith("_partition") else "dynamic"
            runs = [replay(truth,prior,n,planner) for n in range(1,7)]
            if any(len(r["events"])>j or r["writes"]>4 for j,r in enumerate(runs,1)):
                raise ValueError("Exceeded trial budget")
            outcomes.append(dict(id=key, target=truth, method=method, prior=prior, full=runs[-1],
                                 by_step=[r["passed"] for r in runs], short_runs=runs[:-1]))
    archive(folder/"episodes.jsonl.gz", "".join(dump(r)+"\n" for r in outcomes).encode(), save)
    report = dict(split=split, verification=exhaustive(), results=summary(tasks,responses,outcomes))
    if save:
        write(folder/"summary.json",report)
    if report!=read(folder/"summary.json"):
        raise ValueError("Evaluation drift")
    for style,d in report["results"].items():
        print(style, {k:v["budget"] for k,v in d["methods"].items()})
        print("reasoning tokens", {k:r["reasoning"] for k,r in d["routes"].items()})
    return report


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split",choices=BATCH)
    parser.add_argument("--save",action="store_true")
    a=parser.parse_args()
    evaluate(a.split,a.save)
