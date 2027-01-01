"""Build interactive, budgeted retest strategies for two or three possible reset stages."""
from itertools import combinations
import json
import sys

from ..core.data import dump
from ..networks.sim import probes
from ..networks.study import traces
from .acquire import differences, fields, minimum_bits, requirements
from .campaign import response_sets, step
from .retest import clocks


def encode_options(paths, width, mask):
    """Printable order: sink scans 8..15, then the selected internal bits."""
    chosen = [i for i in range(8*(width-1)) if mask & (1 << i)]
    options = []
    for j in range(width):
        codes = set()
        for path in {p[j+1][8:] for p in paths}:
            bits = [(int(c,16) >> (width-1)) & 1 for c in path]
            bits.extend((int(path[i%8],16) >> (i//8)) & 1 for i in chosen)
            code = int("".join(map(str, bits)), 2)
            codes.add(code)
            codes.update(code ^ (1 << k) for k in range(len(bits)))
        options.append(codes)
    return options


def candidates(paths, width):
    # Cover each possible nonempty subset of pairwise separation obligations.
    diffs = differences(paths, width)
    masks = set()
    for subset in range(1, 1 << len(diffs)):
        chosen = [e for j, e in enumerate(diffs) if subset & (1 << j)]
        m = minimum_bits(requirements(chosen))
        if m is not None:
            masks.add(m)
    if width == 3:
        # Pairwise overlaps need not share a common report when clocks are uncertain.
        # Keep the cheapest action that guarantees removing at least one stage as well.
        limit = min((m.bit_count() for m in masks), default=17)
        if limit and not set.intersection(*encode_options(paths, width, 65535)):
            for n in range(limit):
                hit = next((m for bits in combinations(range(16), n)
                            if not set.intersection(*encode_options(paths, width, (m := sum(1 << i for i in bits))))),
                           None)
                if hit is not None:
                    masks.add(hit)
                    break
    return sorted(masks)


def build(bank, width):
    if width not in (2, 3):
        raise ValueError("Only two or three stages")
    outcomes, jobs = {}, {}
    for tag, job in bank.items():
        for mask in candidates(job["paths"], width):
            token = f"{tag}:{mask}"
            outcomes[token] = encode_options(job["paths"], width, mask)
            jobs[token] = dict(test=token, signals=job["signals"], times=job["times"], cut=8,
                               reads=[f"q{width-1}@{i}" for i in range(8, 16)]+fields(mask),
                               extra=mask.bit_count())
    return outcomes, jobs


def optimize(width, outcomes, jobs, budget):
    if type(budget) is not int or not 0 <= budget <= 8*(width-1):
        raise ValueError("Invalid per-run bit allowance")
    pool = {k: v for k, v in outcomes.items() if jobs[k]["extra"] <= budget}
    possibilities = response_sets(pool, width)
    memo = {}

    def choose(s):
        if s in memo:
            return memo[s]
        if s.bit_count() == 1:
            return dict(stage=s.bit_length()-1, rounds=0, extra=0)
        best = None
        for name, groups in possibilities.items():
            answers = sorted({s & g for g in groups if s & g})
            if s in answers:
                continue
            branches = {str(g): choose(g) for g in answers}
            if any(x is None for x in branches.values()):
                continue
            rounds = 1+max(t["rounds"] for t in branches.values())
            extra = jobs[name]["extra"] + max(t["extra"] for t in branches.values())
            if best is None or (rounds, extra) < (best["rounds"], best["extra"]):
                best = dict(rounds=rounds, extra=extra, test=name, branches=branches)
        memo[s] = best
        return best

    tree = choose((1 << width)-1)
    if tree is None:
        unresolved = [list(pair) for pair in combinations(range(width), 2)
                      if all(opts[pair[0]] & opts[pair[1]] for opts in pool.values())]
        return dict(status="unresolved", pairs=unresolved)
    return dict(status="planned", tree=tree, rounds=tree["rounds"], extra=tree["extra"])


def validate(policy, outcomes, jobs, width):
    if policy["status"] == "unresolved":
        if not policy["pairs"]:
            raise ValueError("No inseparable pair")
        return 0
    # Separate replay over actual overlapping reports, without requiring a fixed plan.
    def visit(node, possible):
        if "stage" in node:
            if possible != {node["stage"]}:
                raise ValueError("Invalid label")
            return 0
        key = node["test"]
        table = outcomes[key]
        answers = {}
        for i in possible:
            for code in table[i]:
                answers.setdefault(code, set()).add(i)
        sets = {str(sum(1 << s for s in a)): a for a in answers.values()}
        if set(sets) != set(node["branches"]):
            raise ValueError("Missing observations")
        if jobs[key]["extra"]+max(b["extra"] for b in node["branches"].values()) != node["extra"]:
            raise ValueError("Wrong bit count")
        return len(answers)+sum(visit(node["branches"][k], s) for k, s in sets.items())
    return visit(policy["tree"], set(range(width)))


def recommend(policy, width, table, jobs, history):
    responses = []
    for h in history:
        tag, printed = h["test"], h["bits"]
        if (tag not in jobs or not isinstance(printed, str) or set(printed)-set("01")
                or len(printed) != len(jobs[tag]["reads"])):
            raise ValueError("Use the requested test and one binary digit per read")
        responses.append((tag, int(printed, 2)))
    if policy["status"] == "unresolved" and responses:
        raise ValueError("There is no scheduled test")
    decision = step(policy, table, width, responses)
    if decision["status"] == "request":
        decision["action"] = jobs[decision["test"]]
    return decision


def instance(key, batch, extended):
    from ..networks.study import expand, HOLDOUT, SEEN
    if batch not in ("recent", "previous"):
        raise ValueError("Bad batch")
    net = expand(HOLDOUT if batch == "recent" else SEEN)[2][key]
    tests = list(probes(net))
    if extended and batch == "recent":
        from ..audit.exp117 import actions
        tests.extend(actions().get(key, []))
    bank = {}
    for job in tests:
        paths = [traces(net, dict(job, times=ts)) for ts in clocks(job["times"])]
        bank[job["probe"]] = dict(job, paths=paths)
    return net, bank


def interactive(key, batch="recent", extra=0, extended=False, history=None):
    if type(extended) is not bool:
        raise ValueError("Expected a Boolean flag")
    net, bank = instance(key, batch, extended)
    width = len(net["blocks"])
    outcomes, jobs = build(bank, width)
    policy = optimize(width, outcomes, jobs, extra)
    decision = recommend(policy, width, outcomes, jobs, history or [])
    return dict(key=key, batch=batch, extra=extra, extended=extended, result=decision,
                worst_rounds=policy.get("rounds"), worst_extra=policy.get("extra"))


if __name__ == "__main__":
    try:
        print(dump(interactive(**json.load(sys.stdin))))
    except (KeyError, TypeError, ValueError) as exc:
        sys.exit(f"Invalid offline campaign: {exc}")
