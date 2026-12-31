"""Feed a bounded policy concrete scan observations. The policy cannot query a solver."""
import argparse
from collections import deque
from pathlib import Path

from ..core import compile_scan, parse
from ..core.data import dump, t2_inputs
from .experiment import Decisions, policy, validate_budget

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
    validate_budget(budget)
    if mode not in MODES:
        raise ValueError("Unknown policy mode")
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



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", default="2b1b9a723b0d35a5")
    parser.add_argument("--mode", choices=MODES, default="feedback")
    parser.add_argument("--budget", type=int, default=12)
    parser.add_argument("--model", type=Path, help="Optional, already downloaded Qwen snapshot")
    args = parser.parse_args()
    tasks = t2_inputs()
    if args.id not in tasks:
        parser.error("Unknown task ID")
    model, config = policy(args.model)
    choices = Decisions(config, model)
    split, job = tasks[args.id]
    trace, end = trace_for(job, args.mode, args.budget, choices)
    print(dump(dict(id=args.id, split=split, mode=args.mode, end=end, trace=trace,
                    policy=config, decisions=choices.items)))


if __name__ == "__main__":
    main()
