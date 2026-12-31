"""Exp49: compare glossary-aware policies on saved proposals only."""
import argparse
from decimal import Decimal
from itertools import permutations

from plcbench.change_order import propose, STAGES
from plcbench.deltas import CODES, directive
from plcbench.timing import episode
from plcbench.workspace import ROOT, read, write, dump
from scripts.adaptive_xml import archive
from scripts.delta_study import samples
from scripts.lexicon_study import OUT as OLD

DEST = ROOT/"evidence/49-review"


def check(save=False):
    for a,b in permutations(CODES,2):
        if propose(a,directive(a,b))!=b:
            raise ValueError("Normative command regression")
    tasks = samples()
    keys = {t["id"]:(t["old"],t["note"]) for t in tasks}
    cache = {keys[r["id"]]:r for r in read(OLD/"responses.json") if r["condition"]=="gloss_none_1024"}
    cases, summary = [], {}
    for form in ("explicit","narrative"):
        baseline = set()
        summary[form] = {}
        for stage in STAGES:
            receipts, rows, ok = [], [], set()

            def lookup(old,note):
                r = cache[old,note]
                receipts.append(r)
                return r.get("code")

            for t in tasks:
                if t["form"]!=form:
                    continue
                prior = propose(t["old"],t["note"],stage,lookup)
                run = episode(t["target"],prior,strategy="partition")
                if run["events"][0].get("full_acceptance"):
                    ok.add(t["id"])
                rows.append(dict(id=t["id"],target=t["target"],prior=prior,stage=stage,run=run))
            cases.extend(rows)
            if stage=="original":
                baseline = ok
            d = dict(first=len(ok), final=sum(r["run"]["passed"] for r in rows),
                     writes=sum(r["run"]["writes"] for r in rows),
                     failures=sorted(r["id"] for r in rows if r["id"] not in ok),
                     gained=sorted(ok-baseline),lost=sorted(baseline-ok),
                     calls=[r["id"] for r in receipts],usd=str(sum(Decimal(r["usd"]) for r in receipts)))
            summary[form][stage] = d
            print(form, stage, d["first"], d["final"], d["writes"], len(d["calls"]), d["usd"])
    archive(DEST/"routes.json.gz",dump(cases).encode(),save)
    if save:
        write(DEST/"routes.json",summary)
    if read(DEST/"routes.json")!=summary:
        raise ValueError("Routing results changed")
    return summary


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
