"""Post-run checks. The policy never sees transition tables or hidden histories."""
from functools import lru_cache
from zipfile import ZipFile
import csv
import io
import json

from ..core import equal
from ..core.data import ARCHIVE


@lru_cache(maxsize=1)
def tables():
    with ZipFile(ARCHIVE) as z:
        data = z.read("PLChange-Bench-v1/archive/PLChange-Exp4.zip")
    with ZipFile(io.BytesIO(data)) as z:
        pairs = json.loads(z.read("PLChange/pairs.json"))
        rows = csv.reader(io.StringIO(z.read("PLChange/table.csv").decode()))
        next(rows)
        table = {(i, j, s, u): v for i, j, s, u, v in (map(int, row) for row in rows)}
    return pairs, table


def backend(key, job, split):
    """Use archived compiler transitions, or separate Boolean equations for new fixtures."""
    if split == "package":
        return None
    if split == "fixture":
        def scan(side, state, value):
            a, b, c = (bool(value & bit) for bit in (1, 2, 4))
            if key == "two-tick-history":
                current = a and "Z" in state
                bits = {"X": ("M" if side else "Y") in state, "Z": a, "Y": current}
                if side:
                    bits["M"] = current
                    bits["Y"] = a  # Y reads the just-written Z in NEW.
            elif key == "two-buffers":
                bits = {"X": "P" in state, "Y": "Q" in state, "R": c,
                        "M": a and (not side or c), "N": b and (not side or c),
                        "P": "M" in state and (side or "R" in state),
                        "Q": "N" in state and (side or "R" in state)}
            elif key == "parity-cache":
                bits = {"M": a, "N": b, "X": ("P" in state if side else
                                                ("M" in state) != ("N" in state))}
                if side:
                    bits["P"] = a != b
            else:
                raise ValueError("Unrecognized fixture")
            return frozenset(k for k, v in bits.items() if v)
        return scan

    pairs, table = tables()
    for p in pairs:
        if (p["I"], p["O"]) != (job["I"], job["O"]):
            continue
        for start in (0, 1):
            code = [p["old"], p["new"]]
            if [code[start], code[1 - start]] != [job["old"], job["new"]]:
                continue

            def transition(side, state, value):
                j = start ^ side
                bits = p["O"] + p["locals"][j]
                index = sum(1 << i for i, k in enumerate(bits) if k in state)
                result = table[p["id"], j, index, value]
                return frozenset(k for i, k in enumerate(bits) if result & (1 << i))
            return transition
    raise ValueError(f"No compiled reference for {key}")


def validate_trace(row, job):
    scan = backend(row["id"], job, row["split"])
    if scan is None:
        return 0
    for call in row["trace"]:
        x = y = frozenset()
        for v in call["prefix"]:
            x, y = scan(0, x, v), scan(1, y, v)
        for v in call["suffix"]:
            x, y = scan(1, x, v), scan(1, y, v)
        out = {k: [int(k in x), int(k in y)] for k in job["O"] if k in x ^ y}
        actual = dict(switched=sorted(x), reference=sorted(y), delta=sorted(x ^ y), outputs=out)
        if not equal(actual, call["observation"]):
            raise ValueError(f"Secondary simulator mismatch on {row['id']}")
    return len(row["trace"])


def apply_bits(snapshot, rules):
    """Independent patch evaluator, using an explicit Boolean truth table."""
    state = set(snapshot)
    for name, expr in rules.items():
        if len(expr) == 3:
            pos = 2 * int(expr[0] in snapshot) + int(expr[2] in snapshot)
            value = {"&": "0001", "|": "0111", "^": "0110"}[expr[1]][pos] == "1"
        elif len(expr) == 2:
            value = expr[1] not in snapshot
        else:
            value = expr == "1" or expr in snapshot
        if value:
            state.add(name)
        else:
            state.discard(name)
    return frozenset(state)


def secondary_closure(scan, job, rules):
    """Explore two phases by depth first search, independent of the main BFS and interpreter."""
    inputs = range(1 << len(job["I"]))
    outputs = set(job["O"])
    states = {(0, frozenset(), frozenset())}
    frontier = list(states)
    starts = set()
    edges = 0
    while frontier:
        phase, left, right = frontier.pop()
        for u in inputs:
            a, b = scan(phase, left, u), scan(1, right, u)
            if phase:
                edges += 1
                if (a ^ b) & outputs:
                    return None
            elif (a ^ b) & outputs:
                raise ValueError("Not cold-equivalent")
            successors = [(phase, a, b)]
            if not phase:
                starts.add((a, b))
                successors.append((1, apply_bits(a, rules), b))
            for nxt in successors:
                if nxt not in states:
                    states.add(nxt)
                    frontier.append(nxt)
    return {"histories": len(starts), "pairs": sum(item[0] for item in states), "checked": edges}


def validate_failure(scan, job, rules, failure):
    x = y = frozenset()
    for v in failure["prefix"]:
        x, y = scan(0, x, v), scan(1, y, v)
    old = x
    x = apply_bits(x, rules)
    switch = dict(old=sorted(old), migrated=sorted(x), reference=sorted(y))
    if not equal(switch, failure["at_switch"]):
        raise ValueError("Inconsistent snapshot")
    for i, v in enumerate(failure["suffix"], 1):
        x, y = scan(1, x, v), scan(1, y, v)
        out = {k: [int(k in x), int(k in y)] for k in job["O"] if k in x ^ y}
        if out:
            if not equal(failure["first"], {"scan": i, "outputs": out}):
                raise ValueError("First difference does not match")
            return
    raise ValueError("Spurious reported counterexample")


def validate_repairs(row, job):
    scan = backend(row["id"], job, row["split"])
    if scan is None:
        raise ValueError("This material has no independent simulator")
    validate_failure(scan, job, {}, row["initial"])
    proof = None
    for attempt in row["attempts"]:
        patch = attempt["mapping"]
        expected = attempt["validation"]
        proof = secondary_closure(scan, job, patch)
        if proof is None:
            validate_failure(scan, job, patch, expected["counterexample"])
        elif expected["status"] != "verified" or any(expected[k] != v for k, v in proof.items()):
            raise ValueError("Closure counts do not match")
    if bool(row["artifact"]) != bool(proof):
        raise ValueError("Wrong artifact acceptance")
    return proof
