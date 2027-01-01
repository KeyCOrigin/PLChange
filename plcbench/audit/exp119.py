"""Exercise interactive retest decisions against all stored native response branches."""
from collections import Counter
from ..core.data import ROOT
from ..verification.strategy import build, optimize, validate, recommend
from ..verification.retest import clocks
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp113 import data, REG, BLIND
from .exp117 import BASE, actions


def extended():
    check_native(BASE/"capture")
    refs = {(r["key"], r["probe"]): r["paths"] for r in read_rows(BASE/"capture/runs.jsonl.gz")}
    result = {}
    for key, extra in actions().items():
        bank = {}
        for job in extra:
            name = job["probe"]
            paths = [refs.pop((key, f"{name}/{i}")) for i, _ in enumerate(clocks(job["times"]))]
            bank[name] = dict(job, paths=paths)
        result[key] = bank
    if refs:
        raise ValueError("Unused expanded candidate")
    return result


def walk(net, policy, outcomes, jobs, target):
    width = len(net["blocks"])
    history = []
    while True:
        r = recommend(policy, width, outcomes, jobs, history)
        if r["status"] != "request":
            if r.get("stage") != target:
                raise ValueError("Incorrect diagnosis")
            return history
        tag = r["test"]
        # Pick a valid response leaving the largest remaining candidate set.
        v = max(sorted(outcomes[tag][target]), key=lambda x: sum(x in opts for opts in outcomes[tag]))
        history.append(dict(test=tag, bits=format(v, f"0{len(jobs[tag]['reads'])}b")))
        if len(history) > width-1:
            raise ValueError("Missing progress")


def evaluate(net, bank, baseline=None):
    width = len(net["blocks"])
    outcomes, jobs = build(bank, width)
    policies = {}
    for budget in (0, 1, 2, 8*(width-1)):
        policy = optimize(width, outcomes, jobs, budget)
        checked = validate(policy, outcomes, jobs, width)
        if baseline and budget in (0, 8*(width-1)):
            expected = baseline["views"]["sink" if budget == 0 else "both"]
            if expected.get("rounds") != policy.get("rounds"):
                raise ValueError("Frozen endpoint changed")
        demos = []
        if checked:
            demos = [walk(net, policy, outcomes, jobs, stage) for stage in range(width)]
        policies["full" if budget>2 else str(budget)] = dict(policy, responses=checked, histories=demos)
    return policies


def stats(rows):
    result = {}
    for tag in ("0", "1", "2", "full"):
        solved = [r["plans"][tag] for r in rows if "rounds" in r["plans"][tag]]
        result[tag] = dict(solved=len(solved), tests=sum(p["rounds"] for p in solved),
                           added=sum(p["extra"] for p in solved),
                           distribution=dict(Counter(str(p["rounds"]) for p in solved)))
    return result


def run(out):
    extra = extended()
    results = []
    for batch, src in (("previous", REG), ("recent", BLIND)):
        check_native(src/"result")
        frozen = {r["key"]: r for r in read_rows(src/"result/policies.jsonl.gz")}
        for key, net, bank, meta in data(src):
            plans = evaluate(net, bank, frozen[key])
            results.append(dict(meta, batch=batch, key=key, plans=plans))
            if batch == "recent":
                if key in extra:
                    plans = evaluate(net, dict(bank, **extra[key]))
                results.append(dict(meta, batch="expanded", key=key, plans=plans))
    jsonl(out/"policies.jsonl.gz", results)
    jsonl(out/"failures.jsonl.gz", (r for r in results if r["plans"]["full"]["status"]=="unresolved"))
    example = next(r for r in results if r["batch"]=="recent" and r["plans"]["0"].get("rounds")==2)
    demo = max(example["plans"]["0"]["histories"], key=len)
    jsonl(out/"example.jsonl", [dict(key=example["key"], history=demo[:i]) for i in range(len(demo)+1)])
    return {k: stats(rs) for k, rs in grouped(results, lambda r: r["batch"]).items()}


if __name__ == "__main__":
    command(run, __doc__)
