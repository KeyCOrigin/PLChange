"""Iterate one switch assignment at a time using a supplied feedback function."""
from ..core.data import dump
from ..core.mapping import evaluate, expressions, pins
from .experiment import validate_budget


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



def fix(job, initial, grammar, budget, decisions, check):
    """Pass only observed examples into the proposer. The caller owns the checker."""
    validate_budget(budget)
    failure = initial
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
        outcome = check(mapping, history)
        patches.append(dict(round=turn, edit=edit, mapping=mapping,
                            decisions=[start, len(decisions.items)], validation=outcome))
        if outcome["status"] == "verified":
            return initial, patches, "verified"
        failure = outcome["counterexample"]
    return initial, patches, "budget"
