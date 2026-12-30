"""Finite-state semantics. No archive, label or model access."""
from collections import deque
from functools import lru_cache
import re


def parse(code, inputs, outputs):
    if not isinstance(code, str) or not 1 <= len(code) <= 512:
        raise ValueError("Missing or oversized ladder")
    rows = [r.split() for r in code.split(";")]
    for row in rows:
        if (len(row) < 2 or not re.fullmatch("[A-Z]", row[0])
                or not all(re.fullmatch("[A-Za-z]+", p) for p in row[1:])):
            raise ValueError("Expected coil and nonempty contact paths")
    names = {r[0] for r in rows}
    used = set("".join(p.upper() for _, *paths in rows for p in paths))
    if (len(rows) != len(names) or names.intersection(inputs) or len(names) > 10
            or not names.issuperset(outputs) or used - names - set(inputs)):
        raise ValueError("Check variable declarations, single writes and coil limit")
    return rows, names


def compile_scan(rows, inputs):
    @lru_cache(maxsize=65536)
    def scan(state, value):
        bits = set(state)
        bits.update(k for i, k in enumerate(inputs) if value >> i & 1)
        for coil, *paths in rows:
            on = any(all((ch.upper() in bits) != ch.islower() for ch in p) for p in paths)
            if on:
                bits.add(coil)
            else:
                bits.discard(coil)
        return frozenset(bits.difference(inputs))
    return scan


class Analysis:
    """States are sets of true coils. A new, unwritten bit starts false."""
    def __init__(self, job):
        self.inputs, self.outputs = job["I"], job["O"]
        pins = self.inputs + self.outputs
        if (not self.inputs or not self.outputs or not re.fullmatch("[A-Z]+", pins)
                or len(pins) != len(set(pins)) or len(self.inputs) > 5):
            raise ValueError("Use distinct uppercase I/O names and at most 5 inputs")
        self.domain = range(1 << len(self.inputs))
        old, a = parse(job["old"], self.inputs, self.outputs)
        new, b = parse(job["new"], self.inputs, self.outputs)
        self.old, self.new = compile_scan(old, self.inputs), compile_scan(new, self.inputs)
        self.removed, self.added = sorted(a - b), sorted(b - a)
        self.starts = self._histories()

    def _histories(self):
        # The initial pair is eligible only if a nonempty history reaches it.
        start = (frozenset(), frozenset())
        queue = deque([(start, [])])
        reached = {}
        while queue:
            (x, y), prefix = queue.popleft()
            for value in self.domain:
                pair = self.old(x, value), self.new(y, value)
                if (pair[0] ^ pair[1]).intersection(self.outputs):
                    raise ValueError(f"Cold-start mismatch at inputs {prefix + [value]}")
                if pair not in reached:
                    reached[pair] = prefix + [value]
                    if pair != start:
                        queue.append((pair, reached[pair]))
            if len(reached) > 20000:
                raise ValueError("Cold state budget exceeded")
        return reached

    def probe(self, limit=None):
        """Multi-source BFS over both copies of NEW from all admissible switch points."""
        if self.removed:
            raise ValueError("Internal coil removal rejects migration")
        seen = set(self.starts)
        queue = deque((a, b, h, []) for (a, b), h in self.starts.items())
        checks = depth = 0
        while queue:
            a, b, history, suffix = queue.popleft()
            if limit is not None and len(suffix) >= limit:
                return dict(closed=False, depth=depth, checked=checks)
            depth = len(suffix) + 1
            for v in self.domain:
                x, y = self.new(a, v), self.new(b, v)
                checks += 1
                if (x ^ y).intersection(self.outputs):
                    return dict(closed=False, depth=depth, checked=checks,
                                prefix=history, suffix=suffix + [v])
                if (x, y) not in seen:
                    if len(seen) >= 50000:
                        raise ValueError("Future state budget exceeded")
                    seen.add((x, y))
                    queue.append((x, y, history, suffix + [v]))
        return dict(closed=True, depth=depth, checked=checks, pairs=len(seen),
                    starts=len(self.starts))

    def replay(self, prefix, suffix):
        if self.removed or not all(isinstance(s, list) and 1 <= len(s) <= 256
                                   and all(type(v) is int and v in self.domain for v in s)
                                   for s in (prefix, suffix)):
            raise ValueError("Invalid switch or input sequences")
        x = y = frozenset()
        for value in prefix:
            x, y = self.old(x, value), self.new(y, value)
        rows, first = [], None
        for i, value in enumerate(suffix, 1):
            x, y = self.new(x, value), self.new(y, value)
            rows.append({"scan": i, "input": value, "switched": sorted(x), "reference": sorted(y)})
            if first is None:
                changes = {o: [int(o in x), int(o in y)] for o in self.outputs if (o in x) != (o in y)}
                if changes:
                    first = {"scan": i, "outputs": changes}
        return dict(prefix=prefix, suffix=suffix, rows=rows, first=first)

    def score(self, report):
        """Accept any valid witness. Recompute evidence instead of matching one trace."""
        expected = "rejected"
        proof = {"removed": self.removed}
        if not self.removed:
            proof = self.probe()
            expected = "preserved" if proof["closed"] else "risk"
        verdict = report.get("verdict") == expected
        evidence = report.get("evidence")
        if expected == "risk":
            try:
                result = self.replay(evidence["prefix"], evidence["suffix"])
                valid = result["first"] is not None and equal(evidence, result)
            except (KeyError, TypeError, ValueError):
                valid = False
        elif expected == "rejected":
            bits = evidence.get("removed") if isinstance(evidence, dict) else None
            valid = isinstance(bits, list) and all(type(x) is str for x in bits) and sorted(bits) == self.removed
        else:
            valid = equal(proof, evidence)
        return dict(expected=expected, verdict=verdict, evidence=valid, verification=proof)


def equal(a, b):
    """JSON equality preserving the distinction between integers and booleans."""
    import json
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
