"""Find minimal sufficient subsets of a finite machine's fields at a scan boundary."""
from collections import deque
from itertools import combinations


def reachable_histories(machine):
    """Nonempty observed histories. The initial state is eligible only if revisited."""
    queue = deque([(machine.initial, ())])
    histories, outputs = {}, {}
    while queue:
        state, prefix = queue.popleft()
        for signal in machine.alphabet:
            dest, q = machine.step(state, signal)
            if dest in histories:
                if outputs[dest] != q:
                    raise ValueError("Include the latest output in state before analyzing this machine")
                continue
            histories[dest], outputs[dest] = prefix + (signal,), q
            if dest != machine.initial:
                queue.append((dest, histories[dest]))
    return histories, outputs


def classes(machine, states):
    """Partition refinement over all common future input sequences, with first-scan snapshots."""
    states = sorted(states)
    index = {state: i for i, state in enumerate(states)}
    table = [[machine.step(state, u) for u in machine.alphabet] for state in states]
    table = [tuple((index[dest], q) for dest, q in moves) for moves in table]
    labels = [0] * len(states)
    sizes = []
    for _ in range(len(states) + 1):
        codes, updated = {}, []
        for row in table:
            key = tuple((q, labels[dest]) for dest, q in row)
            updated.append(codes.setdefault(key, len(codes)))
        if not sizes:
            first = dict(zip(states, updated))
        sizes.append(len(codes))
        if labels == updated:
            return first, dict(zip(states, labels)), sizes
        labels = updated
    raise AssertionError("Finite partition did not stabilize")


def projections(fields, signatures):
    """Return every smallest sufficient coordinate mask and one conflict for every failed mask."""
    enough, conflicts = [], []
    for size in range(len(fields) + 1):
        for js in combinations(range(len(fields)), size):
            names = tuple(fields[j] for j in js)
            reps = {}
            for state, sig in signatures.items():
                projected = tuple(state[j] for j in js)
                previous = reps.setdefault(projected, state)
                if signatures[previous] != sig:
                    conflicts.append((names, previous, state))
                    break
            else:
                enough.append(names)
    if not enough:
        raise ValueError("The complete field vector does not determine the target")
    return [item for item in enough if len(item) == len(enough[0])], conflicts


class StateAnalysis:
    """Only query the transition, migration and replay interfaces; no oracle labels or risk rules."""

    def __init__(self, machine, fields, policies):
        self.machine, self.fields, self.policies = machine, tuple(fields), tuple(policies)
        if len(fields) != len(machine.initial) or len(set(fields)) != len(fields):
            raise ValueError("Name each state coordinate exactly once")
        self.histories, self.outputs = reachable_histories(machine)
        # Some migrations introduce states unreachable from any ordinary history.
        expanded = set(self.histories)
        expanded.update(machine.migrate(s, p) for s in self.histories for p in self.policies)
        todo = list(expanded)
        while todo:
            source = todo.pop()
            for signal in machine.alphabet:
                nxt, _ = machine.step(source, signal)
                if nxt not in expanded:
                    expanded.add(nxt)
                    todo.append(nxt)
        self.first, self.full, self.sizes = classes(machine, expanded)

    def advance(self, state, known):
        for signal in known:
            state, _ = self.machine.step(state, signal)
        return state

    def analyze(self, target, policy=None, known=(), single=False):
        """Project the state *before* a fixed input word. Switch immediately after that word."""
        if target not in ("current", "future", "paired"):
            raise ValueError("Unknown observable")
        if (target == "paired" and policy not in self.policies) or (target != "paired" and policy):
            raise ValueError("Only paired comparison takes an enumerated migration")
        labels = self.first if single else self.full
        signatures, endpoints = {}, {}
        for s in self.histories:
            after = self.advance(s, known)
            if target == "current":
                signatures[s] = (self.outputs[after],)
            else:
                branches = (after,)
                if target == "paired":
                    branches += (self.machine.migrate(after, policy),)
                endpoints[s] = branches
                signatures[s] = tuple(labels[b] for b in branches)
        masks, conflicts = projections(self.fields, signatures)
        failures = []
        for names, a, b in conflicts:
            item = dict(kept=names, histories=(self.histories[a], self.histories[b]),
                        states=(a, b))
            if target == "current":
                item.update(side="current", q=(signatures[a][0], signatures[b][0]))
            else:
                branch = next(i for i, value in enumerate(signatures[a]) if value != signatures[b][i])
                x, y = endpoints[a][branch], endpoints[b][branch]
                suffix = self.machine.witness(x, y)
                if not suffix or (single and len(suffix) != 1):
                    raise ValueError("Partition conflict failed independent search")
                item.update(side="original" if branch == 0 else "migrated", witness=suffix)
            self.check_conflict(item, policy, known)
            failures.append(item)
        return dict(target=target, policy=policy, known=tuple(known), single=single,
                    classes=len(set(signatures.values())), minimal=masks, failures=failures)

    def check_conflict(self, failure, policy, known):
        # Replay both prefixes and common continuation, including the declared switch side.
        positions = [self.fields.index(f) for f in failure["kept"]]
        states, projected, outputs = [], set(), []
        for prefix in failure["histories"]:
            s = self.machine.initial
            for u in prefix:
                s, q = self.machine.step(s, u)
            projected.add(tuple(s[j] for j in positions))
            for u in known:
                s, q = self.machine.step(s, u)
            if failure["side"] == "migrated":
                s = self.machine.migrate(s, policy)
            states.append(s)
            outputs.append(q)
        if len(projected) != 1:
            raise ValueError("Two histories differ in a kept field")
        if failure["side"] == "current":
            if outputs[0] == outputs[1]:
                raise ValueError("Expected a current Q difference")
        else:
            suffix = failure["witness"]
            if self.machine.replay(*states, suffix) != len(suffix):
                raise ValueError("Observable separation did not replay")
