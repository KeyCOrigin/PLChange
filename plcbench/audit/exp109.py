"""Validate exact acquisition policies, false certainty and independent-read assumptions."""
from collections import Counter
from itertools import combinations

from ..core.data import ROOT
from ..verification.active import plan, follow
from ..verification.active_logs import columns_for, readings, query, SOURCES
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp108 import BASE, collisions, pack

OUT = ROOT/"evidence/109-selection"


def certify(ws, columns, policy):
    labels = [w["stage"] for w in ws]
    if policy["status"] == "unresolved":
        i, j = policy["witness"]
        if labels[i] == labels[j] or any(v[i] != v[j] for v in columns.values()):
            raise ValueError("Invalid impossibility certificate")
        return None
    if policy["status"] != "planned":
        raise ValueError("Unexpected result")
    costs, fixed = [], {}
    for w in ws:
        values = readings(w)
        response = follow(policy["tree"], values)
        if response["label"] != w["stage"] or set(response["asked"]) - set(columns):
            raise ValueError("Wrong stage or forbidden observation")
        costs.append(response["cost"])
        if policy["exact"]:
            sig = tuple(values[k] for k in policy["fixed_fields"])
            if fixed.setdefault(sig, w["stage"]) != w["stage"]:
                raise ValueError("Fixed plan not sufficient")
    if max(costs) != policy["cost"]:
        raise ValueError("Unattained worst case")
    return max(costs)


def misclassify(ws):
    # False certainty under a second corruption, when inference assumes at most one.
    _, one = collisions(ws)
    words = {pack(w["replica"]) for w in ws}
    all_one = {v ^ mask for v in words for mask in [0]+[1<<i for i in range(32)]}
    certain = {x: next(w["stage"] for w in ws if (pack(w["replica"]) ^ x).bit_count() <= 1)
               for x in all_one if x not in one}
    seen = set()
    for stage, value in sorted({(w["stage"], pack(w["replica"])) for w in ws}):
        for a, b in combinations(range(32), 2):
            noisy = value ^ (1 << a) ^ (1 << b)
            if noisy in certain and certain[noisy] != stage:
                seen.add((stage, value, noisy))
    return sorted(seen)


def run(out):
    check_native(BASE)
    groups = {g["case"]: g for g in read_rows(BASE/"groups.jsonl.gz")}
    sources = dict(all=SOURCES, original=("original",), time=("time",), unavailable=(), backup=("backup",))
    decisions, faults, wrong, blind = [], [], [], []
    cases = read_rows(BASE/"conflicts.jsonl.gz")
    for c in cases:
        group = groups[c["case"]]
        ws = [group["worlds"][i] for i in c["candidates"]]
        record = dict(case=c["case"], observed=c["observed"])
        policies = {}
        for name, subset in sources.items():
            cols = columns_for(ws, subset)
            p = plan([w["stage"] for w in ws], cols)
            certify(ws, cols, p)
            policies[name] = p
        full = policies["all"]
        refs = columns_for(ws, SOURCES)
        greedy = plan([w["stage"] for w in ws], refs, greedy=True)
        certify(ws, refs, greedy)
        anchor = "backup.q0@8"
        sufficient = {refs[anchor][i] for i, w in enumerate(ws) if not w["stage"]}.isdisjoint(
            {refs[anchor][i] for i, w in enumerate(ws) if w["stage"]})
        # Failures of independence: read the same damaged bit instead of the trusted copy.
        ask = full["tree"]["read"]
        if not ask.startswith("backup.") or full["cost"] != 1:
            raise ValueError("Expected one backup bit on this frozen diagnostic")
        k, i = map(int, ask.split("q")[1].split("@"))
        val = (int(c["observed"][i]) >> k) & 1
        unsafe = follow(full["tree"], {ask: val})
        counter = next((w for w in ws if w["stage"] != unsafe["label"]), None)
        if counter:
            faults.append(dict(record, field=ask, damaged=val, decision=unsafe["label"], truth=counter))
        decisions.append(dict(record, policies=policies, greedy=greedy, fixed_first=sufficient))
    for case in sorted({r["case"] for r in cases}):
        group = groups[case]
        ws = group["worlds"]
        vals = columns_for(ws, SOURCES)
        plan_all = plan([w["stage"] for w in ws], vals)
        certify(ws, vals, plan_all)
        blind.append(dict(case=case, plan=plan_all))
        wrong.extend(dict(case=case, stage=s, truth=x, observed=y) for s, x, y in misclassify(ws))
    sample = cases[0]
    jsonl(out / "example.jsonl", [dict(case=sample["case"], observed=sample["observed"])])
    jsonl(out / "decisions.jsonl.gz", decisions)
    jsonl(out / "no_log.jsonl.gz", blind)
    jsonl(out / "violated_independence.jsonl.gz", faults)
    jsonl(out / "two_errors.jsonl.gz", wrong)
    return dict(logs=len(decisions), groups=len(blind), false_independence=len(faults),
                wrong_two_errors=len(wrong), fixed_first=sum(r["fixed_first"] for r in decisions),
                fields=dict(Counter(r["policies"]["all"]["tree"]["read"] for r in decisions)),
                solved={k: sum(d["policies"][k]["status"]=="planned" for d in decisions) for k in sources},
                no_log=[(d["plan"]["cost"], d["plan"]["fixed_cost"]) for d in blind],
                cost={m: dict(Counter(str(p["cost"]) for p in plans)) for m, plans in
                      [("exact", [d["policies"]["all"] for d in decisions]), ("greedy", [d["greedy"] for d in decisions])]})


if __name__ == "__main__":
    command(run, __doc__)
