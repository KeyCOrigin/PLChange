"""Audit visible final model answers without retaining request headers or hidden reasoning."""
import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from plcbench.repair_xml import public_answer
from plcbench.workspace import ROOT, read, sha, write
from scripts.agent_xml import LEDGER

EV = ROOT / "evidence"
AUDIT = EV / "37-review"
GROUPS = ["32-agent", "33-compare/pilot", "33-compare/matched", "33-compare/single", "36-blind/runs"]


def persisted():
    # An allowlist for this experiment's anonymous action JSON. Never export raw responses wholesale.
    out = {}
    for p in LEDGER.glob("*.json"):
        item = read(p)
        if "answer" in item:
            a = item["answer"]
            if not re.fullmatch(r'[a-zA-Z0-9 ,{}\[\]":.\n\t_-]+', a) or len(a)>1200:
                raise ValueError("Inspect unexpected answer before publication")
            json.loads(a)
            out[sha(a.encode())] = a
    return out


def audit(answers):
    records = {}
    total = Decimal(0)
    calls = 0
    seen = set()
    for group in GROUPS:
        design = read(EV/group/"design.json")
        for mode in design["policies"]:
            if not mode.startswith(("qwen", "deepseek")):
                continue
            for feedback in design["feedback"]:
                name = mode + ("-feedback" if feedback else "-binary")
                stats = Counter()
                routes = Counter()
                for task in design["tasks"]:
                    row = read(EV/group/name/(task+".json"))
                    for event in row["events"]:
                        a = event["api"]
                        digest = a["answer_sha256"]
                        raw = answers[digest]
                        seen.add(digest)
                        actual, _ = public_answer(dict(answer=raw), single=mode.endswith("-one"))
                        if sha(raw.encode()) != digest or actual != event["action"]:
                            raise ValueError("Action/response mismatch")
                        obj = json.loads(raw)
                        if isinstance(obj, dict) and {"base","flip","probe"} <= set(obj):
                            stats["mixed"] += 1
                        stats[event["status"]] += 1
                        routes[a["provider"]] += 1
                        total += Decimal(str(a["cost"]))
                        calls += 1
                records[f"{group}/{name}"] = dict(outcomes=stats, providers=routes)
    smoke = read(EV/"30-import/smoke.json")
    smoke_cost = sum(Decimal(str(x["usage"]["cost"])) for x in smoke if x["ok"])
    if seen != set(answers):
        raise ValueError("Unreferenced answer")
    return dict(experiment_calls=calls, smoke_requests=len(smoke), smoke_ok=sum(x["ok"] for x in smoke),
                experiment_usd=str(total), smoke_usd=str(smoke_cost), known_usd=str(total+smoke_cost),
                groups=records)


def check(save=False):
    path = AUDIT/"actions.json"
    if save:
        write(path, persisted())
    result = audit(read(path))
    if save:
        write(AUDIT/"usage.json", result)
    if result != read(AUDIT/"usage.json"):
        raise ValueError("Response summary mismatch")
    print({k: v for k,v in result.items() if k != "groups"})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    check(p.parse_args().save)
