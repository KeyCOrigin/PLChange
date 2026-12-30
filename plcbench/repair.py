"""Counterexample-guided repair of migration mappings in the offline LD sandbox."""
import argparse
from collections import Counter
from pathlib import Path

from .discover import check_run
from .experiment import (Decisions, cases, fingerprint, policy, read_rows, save,
                         validate_budget, verify)
from .migration import Checker, compare, evaluate, expressions, pins
from .workspace import dump, read

VERSION = "repair-v1"


def propose(job, failed, mapping, grammar, decisions):
    """Synthesize a single assignment from observed mismatches, not the state graph."""
    sources, targets = pins(job)
    latest = failed[-1]["at_switch"]
    changed = set(latest["migrated"]) ^ set(latest["reference"])
    samples = [f["at_switch"] for f in failed]
    proposals = {}
    for target in targets:
        if target not in changed:
            continue
        choices = [expr for expr in expressions(sources, grammar)
                   if all(evaluate(expr, s["old"]) == (target in s["reference"]) for s in samples)]
        if choices:
            proposals[target] = choices
    if not proposals:
        return None
    context = (
        "Repair only the PLC switch mapping. Each expression reads the original OLD snapshot. "
        "Unlisted bits retain their old value, new bits default to zero. Match the reference "
        "state and preserve future outputs. Try a different mapping after failure.\n"
        f"Programs: {dump(job)}. Current mapping: {dump(mapping)}. "
        f"Seen snapshots: {dump(samples)}. Last failure: {dump(failed[-1]['first'])}.\n"
    )
    target = decisions.choose(context + f"Select one failing local: {list(proposals)}.", list(proposals))
    # Shortlist only after filtering all the observations. No verifier pass/fail is used to rank options.
    choices = {str(i): x for i, x in enumerate(proposals[target][:10])}
    prompt = context + f"Choose a code for {target}. Expressions: {dump(choices)}. Return one digit."
    code = decisions.choose(prompt, list(choices))
    return dict(target=target, expression=choices[code], eligible=len(proposals[target]),
                shortlist=choices)


def fix(job, witness, grammar, budget, decisions):
    checker = Checker(job, grammar)
    failure = compare(checker.engine, {}, witness["prefix"], witness["suffix"])
    if not failure or failure["first"] != witness["first"]:
        raise ValueError("Missing verified original failure")
    initial = failure
    failed, history, patches = [], [], []
    mapping = {}
    for turn in range(1, budget + 1):
        failed.append(failure)
        pair = failure["prefix"], failure["suffix"]
        if pair not in history:
            history.append(pair)
        start = len(decisions.items)
        edit = propose(job, failed, mapping, grammar, decisions)
        if edit is None:
            return initial, patches, "no-fitting-rule"
        mapping = {**mapping, edit["target"]: edit["expression"]}
        outcome = checker.test(mapping, history)
        patches.append(dict(round=turn, edit=edit, mapping=mapping,
                            decisions=[start, len(decisions.items)], validation=outcome))
        if outcome["status"] == "verified":
            return initial, patches, "verified"
        failure = outcome["counterexample"]
    return initial, patches, "budget"


def episode(row, job, config, model=None, recorded=None):
    d = Decisions(config["policy"], model, recorded)
    initial, patches, status = fix(job, row["witness"], config["grammar"], config["budget"], d)
    # A failed or partial candidate must never be exported as an accepted patch.
    artifact = None
    if status == "verified":
        artifact = dict(format="simultaneous-switch-v1", task=row["task"],
                        mapping=patches[-1]["mapping"], original_witness=fingerprint(row["witness"]))
    return dict(id=row["id"], task=row["task"], split=row["split"], initial=initial,
                attempts=patches, decisions=d.items, status=status, artifact=artifact)


def summary(rows):
    attempts = [stage for r in rows for stage in r["attempts"]]
    return dict(tasks=len(rows), status=Counter(r["status"] for r in rows),
                rounds=len(attempts), checks=Counter(p["validation"]["status"] for p in attempts),
                first_try=sum(r["status"] == "verified" and len(r["attempts"]) == 1 for r in rows),
                after_revision=sum(r["status"] == "verified" and len(r["attempts"]) > 1 for r in rows),
                model_calls=sum("logits" in d for r in rows for d in r["decisions"]),
                failed=[r["id"] for r in rows if not r["artifact"]])


def run(source, folder, grammar, budget, weights=None, package=None, check=False):
    validate_budget(budget)
    if grammar not in ("literal", "boolean"):
        raise ValueError("Unknown grammar")
    check_run(source, package)
    tasks = cases(package)
    # Do not feed hidden verdicts, the simulator's state graph or unused cases to the policy.
    seeds = [r for r in read_rows(source) if r["witness"]]
    if not seeds:
        raise ValueError("No witnessed failure to repair")
    if check:
        model, config = None, read(folder / "config.json")["policy"]
        actions = {r["id"]: r["decisions"] for r in read_rows(folder)}
    else:
        model, config = policy(weights)
        actions = {}
    meta = dict(experiment=VERSION, source=fingerprint(read(source / "hashes.json")),
                grammar=grammar, budget=budget, policy=config, ids=[r["id"] for r in seeds])
    rows = (episode(r, tasks[r["id"]][2], meta, model, actions.get(r["id"])) for r in seeds)
    if check:
        return verify(folder, meta, rows, summary)
    save(folder, meta, rows, summary)
    return check_repairs(source, folder, package)


def check_repairs(source, folder, package=None):
    meta = read(folder / "config.json")
    return run(source, folder, meta["grammar"], meta["budget"], package=package, check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="verified discovery directory")
    p.add_argument("folder", type=Path)
    p.add_argument("--package", type=Path)
    p.add_argument("--grammar", choices=["literal", "boolean"], default="boolean")
    p.add_argument("--budget", type=int, default=8)
    p.add_argument("--model", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    print(dump(check_repairs(args.source, args.folder, args.package) if args.check else
               run(args.source, args.folder, args.grammar, args.budget, args.model, args.package)))
