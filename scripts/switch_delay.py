"""Discrete post-switch observers over the real scan-order project. Offline only."""
from collections import deque
from copy import deepcopy
from difflib import unified_diff
from itertools import product
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory

from plcbench.portable import Package, Program, LD, inventory
from plcbench.openplc import FLIP
from plcbench.workspace import read, sha, write, ROOT

DATA = ROOT / "fixtures/portable"
OUT = ROOT / "evidence/34-switch"
JOB = "sequence-select"


def correction(pack, out):
    """A local rule expands the first failed output. Reopen each genuine LD rewrite."""
    pending = deque([([], pack.graph)])
    seen, attempts = set(), []
    while pending:
        edits, graph = pending.popleft()
        raw = graph.render()
        if sha(raw) in seen:
            continue
        seen.add(sha(raw))
        path = out / LD
        path.write_bytes(raw)
        if inventory(out) != (pack.files | {str(LD): sha(raw)}):
            raise ValueError("Nonlocal edit")
        reopened = Program(path.read_bytes())
        result = pack.grade(reopened, JOB)
        patch = "".join(unified_diff(pack.raw.decode().splitlines(True), raw.decode().splitlines(True),
                                     "a/" + str(LD), "b/" + str(LD)))
        attempts.append(dict(sites=edits, result=result, digest=sha(raw), patch=patch))
        if result["passed"]:
            return reopened, attempts
        for output in result["counterexample"]["delta"]:
            for site, contact in reopened.contacts(output):
                if site in edits:
                    continue
                child = deepcopy(reopened)
                dict(child.contacts(output))[site]["variant"] = FLIP[contact["variant"]]
                pending.append((edits+[site], child))
    raise ValueError("No feasible repair")


def monitor(kind, limit, state, bit):
    count, prev = state
    if kind == "ton":
        count = count + 1 if bit else 0
    elif kind == "ctu":
        count += int(bit and not prev)
    else:
        raise ValueError(kind)
    return min(count, limit), bit


def histories(old, reference, vectors):
    """For every reachable pair, include every last input. Keep one shortest prefix."""
    init = (False,) * len(old.state)
    q = deque([((init, init), [])])
    visited, records = {(init, init)}, {}
    while q:
        (a, b), prefix = q.popleft()
        for v in vectors:
            pair = old.scan(a, v), reference(b, v)
            records.setdefault((*pair, v), prefix+[v])
            if pair not in visited:
                q.append((pair, prefix+[v]))
                visited.add(pair)
    return records


def grade(graph, reference, histories, vectors, kind, threshold, migration):
    """Multi-source BFS. Equal program and monitor states stay equal by cold equivalence."""
    q, visited = deque(), set()
    initial = (False,) * len(graph.state)
    for (a, b, last), prefix in histories.items():
        if migration == "zero":
            a = initial
        elif migration != "keep":
            rebased = graph.scan(initial, last)
            a = tuple(new if k in migration else old for k, new, old in zip(graph.state, rebased, a))
        state = a, b, (0, False), (0, False)
        if state not in visited:
            visited.add(state)
            q.append((state, prefix, []))
    pump = graph.state.index("K1_Pumpe")
    count = 0
    while q:
        (a, b, x, y), prefix, steps = q.popleft()
        if a == b and x == y:
            continue
        for v in vectors:
            count += 1
            c, d = graph.scan(a, v), reference(b, v)
            u = monitor(kind, threshold, x, c[pump])
            w = monitor(kind, threshold, y, d[pump])
            nxt = c, d, u, w
            log = steps+[dict(inputs=v, actual=c, expected=d, left=u[0], right=w[0])]
            if (u[0] == threshold) != (w[0] == threshold):
                return dict(passed=False, transitions=count, after_switch=len(log),
                            first_raw=next(i for i, s in enumerate(log, 1)
                                           if s["actual"][pump] != s["expected"][pump]),
                            prefix=prefix, suffix=log)
            if nxt not in visited:
                visited.add(nxt)
                q.append((nxt, prefix, log))
    return dict(passed=True, transitions=count, states=len(visited))


def experiment():
    pack = Package(DATA/"sequence", read(DATA/"sequence.json"))
    pack.inspect()
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "work"
        pack.reset(dest)
        graph, attempts = correction(pack, dest)
    # Strengthen the cold check to all states, required by the equal-state pruning rule.
    vectors = list(product((False, True), repeat=len(graph.inputs)))

    def reference(s, v):
        values = pack.jobs[JOB](dict(zip(graph.state, s)), dict(zip(graph.inputs, v)))
        return tuple(values[k] for k in graph.state)

    for state in product((False, True), repeat=len(graph.state)):
        for v in vectors:
            if graph.scan(state, v) != reference(state, v):
                raise ValueError("Invalid all-state pruning")
    prefixes = histories(pack.graph, reference, vectors)
    rows = {}
    for kind, limit in [("ton", 1), ("ton", 4), ("ton", 17), ("ton", 32), ("ctu", 2), ("ctu", 3)]:
        rows[f"{kind}-{limit}"] = {}
        for m in ("keep", "zero", *[[k] for k in graph.state]):
            rows[f"{kind}-{limit}"][m if isinstance(m, str) else m[0]] = grade(
                graph, reference, prefixes, vectors, kind, limit, m)
    return dict(inputs=graph.inputs, state=graph.state, cold=attempts, history_seeds=len(prefixes),
                all_state_checks=2**len(graph.state)*len(vectors), observers=rows)


def check(save=False):
    from plcbench.workspace import dump
    report = experiment()
    if save:
        write(OUT/"report.json", report)
        (OUT/"sequence.patch").write_text(report["cold"][-1]["patch"])
    if (dump(report) != dump(read(OUT/"report.json")) or
            (OUT/"sequence.patch").read_text() != report["cold"][-1]["patch"]):
        raise ValueError("State experiment drift")
    print(len(report["cold"]), "versions,", report["history_seeds"], "pre-switch seeds")
    for k, group in report["observers"].items():
        print(k, group["keep"].get("after_switch"), [m for m, r in group.items() if r["passed"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    check(parser.parse_args().save)
