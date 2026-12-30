"""Construct counterexamples one chosen input at a time, without a witness oracle."""
import argparse
from collections import Counter, deque
from pathlib import Path

from .experiment import Decisions, cases, policy, read_rows, save, validate_budget, verify
from .logic import Analysis, compile_scan, parse
from .workspace import dump, read

VERSION = "discover-v1"
SYMBOLS = "0123456789abcdefghijklmnopqrstuv"  # one tokenizer token per 5-bit value
MODES = ("blind", "feedback", "agent")


def choose_branch(job, history, future, trace, remaining, decide):
    """Let the policy trade off following a difference, backtracking, and setup."""
    options = {}
    if future:
        options["extend"] = future[-1]
        earlier = next((node for node in reversed(future[:-1]) if node[3]), None)
        if earlier:
            options["retry"] = earlier
    if history:
        options["history"] = history[0]
        if len(history) > 1 and history[-1][3]:
            options["before"] = history[-1]
    if not options:
        return None, None
    details = {}
    for name, (prefix, suffix, (a, b), values) in options.items():
        details[name] = dict(prefix=prefix, suffix=suffix, delta=sorted(a ^ b), remaining=len(values))
    prev = trace[-1]["observation"] if trace else {}
    prompt = (
        "Expose different observed outputs after a PLC update. Select the next simulation branch. "
        "extend: propagate a difference through NEW. retry: try another input at an earlier switch "
        "state. history: vary an old input. before: lengthen the most recent old history. "
        "Choose based on previous feedback and remaining time.\n"
        f"Programs: {dump(job)}. Last scan: {dump(prev)}. Remaining scans: {remaining}. "
        f"Live branches: {dump(details)}. Return one branch name."
    )
    branch = decide.choose(prompt, list(options))
    return branch, options[branch]


def trace_for(job, mode, budget, decide):
    """No calls to Analysis, its history graph, or the grader while choosing inputs."""
    old, a = parse(job["old"], job["I"], job["O"])
    new, b = parse(job["new"], job["I"], job["O"])
    if a - b:
        return [], "rejected"
    before, after = compile_scan(old, job["I"]), compile_scan(new, job["I"])
    domain = list(range(1 << len(job["I"])))
    zero = (frozenset(), frozenset())
    # Nodes carry a concrete history, a suffix, the current state pair and untried actions.
    history = deque([([], [], zero, domain.copy())])
    future = []
    reached, compared = {zero}, set()
    trace = []
    blind = ([], [], zero, domain.copy())
    for _ in range(budget):
        if mode == "blind":
            prefix, suffix, state, available = blind
            phase = "before" if not prefix else "after"
            reason = "fixed-window"
        else:
            while future and not future[-1][3]:
                future.pop()
            while history and not history[0][3]:
                history.popleft()
            if mode == "agent":
                reason, node = choose_branch(job, history, future, trace, budget - len(trace), decide)
                if node is None:
                    return trace, "frontier-empty"
                prefix, suffix, state, available = node
                phase = "after" if reason in ("extend", "retry") else "before"
            elif future:
                prefix, suffix, state, available = future[-1]
                phase = "after"
                reason = "follow-delta" if not suffix else "extend-or-branch"
            elif history:
                prefix, suffix, state, available = history[0]
                phase = "before"
                reason = "start" if not trace else "vary-history"
            else:
                return trace, "frontier-empty"
        detail = ""
        if mode != "blind":
            previous = trace[-1]["observation"] if trace else {}
            detail = (f"Switched side true bits: {sorted(state[0])}. Reference: {sorted(state[1])}. "
                      f"Last simulation: {dump(previous)}. Strategy: {reason}.\n")
        codes = {SYMBOLS[v]: v for v in available}
        prompt = (
            "Try to expose an output mismatch after switching a Boolean PLC to NEW. "
            "Each rung starts with the coil. Spaces separate OR paths, letters are AND, "
            "lowercase negates a contact. First input is the low bit. Select one integer input.\n"
            f"Program: {dump(job)}. Phase: {phase}. History: {prefix}. Suffix: {suffix}.\n"
            f"{detail}Codes for inputs: {dump(codes)}. Return one code."
        )
        value = codes[decide.choose(prompt, list(codes))]
        available.remove(value)
        left = (before if phase == "before" else after)(state[0], value)
        right = after(state[1], value)
        if phase == "before":
            prefix = prefix + [value]
        else:
            suffix = suffix + [value]
        delta = left ^ right
        outputs = {k: [int(k in left), int(k in right)] for k in job["O"] if k in delta}
        trace.append(dict(phase=phase, strategy=reason, prefix=prefix, suffix=suffix,
                          observation=dict(switched=sorted(left), reference=sorted(right),
                                           delta=sorted(delta), outputs=outputs)))
        if outputs:
            if phase == "before":
                raise ValueError("Cold start violated")
            return trace, "witness"
        pair = left, right
        if mode == "blind":
            # No feedback except the stopping condition. One history, then six future inputs.
            if not suffix:
                blind_root = available
            if len(suffix) == 6:
                blind = ([], [], zero, blind_root or domain.copy())
            else:
                blind = (prefix, suffix, pair, domain.copy())
        else:
            if phase == "before" and pair not in reached:
                reached.add(pair)
                history.append((prefix, [], pair, domain.copy()))
            # Equal successor states cannot diverge under the same deterministic NEW program.
            if delta and pair not in compared:
                compared.add(pair)
                future.append((prefix, suffix, pair, domain.copy()))
    return trace, "budget"


def episode(key, case, config, model=None, recorded=None):
    split, version, job = case
    dec = Decisions(config["policy"], model, recorded)
    trace, end = trace_for(job, config["mode"], config["budget"], dec)
    # Only after the policy terminates: classify misses and independently replay its own witness.
    judge = Analysis(job)
    report = None
    if end == "witness":
        last = trace[-1]
        report = judge.replay(last["prefix"], last["suffix"])
        if report["first"] != {"scan": len(last["suffix"]), "outputs": last["observation"]["outputs"]}:
            raise ValueError("Invalid witness")
    truth = judge.score({})["expected"]
    if (truth == "rejected") != (end == "rejected") or (report and truth != "risk"):
        raise ValueError("Search and verifier disagree")
    return dict(id=key, split=split, task=version, trace=trace, decisions=dec.items, end=end,
                witness=report, evaluation=truth)


def summary(rows):
    metrics = {}
    for group in sorted({r["split"] for r in rows}):
        cases_ = [r for r in rows if r["split"] == group]
        metrics[group] = {
            "total": len(cases_), "risk": sum(r["evaluation"] == "risk" for r in cases_),
            "found": sum(r["end"] == "witness" for r in cases_),
            "missed": [r["id"] for r in cases_ if r["evaluation"] == "risk" and not r["witness"]],
            "termination": Counter(r["end"] for r in cases_),
            "steps": sum(len(r["trace"]) for r in cases_),
            "model_calls": sum("logits" in d for r in cases_ for d in r["decisions"]),
        }
    return metrics


def run(folder, mode, budget, weights=None, package=None, check=False):
    validate_budget(budget)
    if mode not in MODES:
        raise ValueError("Unknown input strategy")
    tasks = cases(package)
    if check:
        model, info = None, read(folder / "config.json")["policy"]
        decisions = {r["id"]: r["decisions"] for r in read_rows(folder)}
    else:
        model, info = policy(weights)
        decisions = {}
    config = dict(experiment=VERSION, ids=list(tasks), mode=mode, budget=budget, policy=info)
    rows = (episode(key, task, config, model, decisions.get(key)) for key, task in tasks.items())
    if check:
        return verify(folder, config, rows, summary)
    save(folder, config, rows, summary)
    return check_run(folder, package)


def check_run(folder, package=None):
    config = read(folder / "config.json")
    return run(folder, config["mode"], config["budget"], package=package, check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--package", type=Path)
    p.add_argument("--mode", choices=MODES, default="agent")
    p.add_argument("--budget", type=int, default=12)
    p.add_argument("--model", type=Path, help="local Qwen snapshot, otherwise first untried action")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    result = check_run(args.folder, args.package) if args.check else run(
        args.folder, args.mode, args.budget, args.model, args.package)
    print(dump(result))
