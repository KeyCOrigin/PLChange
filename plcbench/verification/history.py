"""Find a sufficient replay suffix without assuming the unknown pre-suffix state is cold."""
from functools import lru_cache


class HistoryIndex:
    """Reverse-compose known scan transitions with the classes of each observable."""

    def __init__(self, engine, policy):
        if policy not in engine.policies:
            raise ValueError("Unknown policy")
        self.engine = engine
        self.machine = b = engine.machine
        self.policy = policy
        self.states = list(engine.histories)
        if b.initial not in engine.histories:
            raise ValueError("Include the cold state among the admissible starts")
        index = {s: i for i, s in enumerate(self.states)}
        self.steps = {u: [index[b.step(s, u)[0]] for s in self.states] for u in b.alphabet}
        self.bases = {}
        for name, labels in (("current", engine.outputs), ("normal", engine.full),
                             ("one", engine.first), ("paired", engine.full)):
            codes, values = {}, []
            for state in self.states:
                sig = (labels[state],)
                if name in ("one", "paired"):
                    sig += (labels[b.migrate(state, policy)],)
                values.append(codes.setdefault(sig, len(codes)))
            self.bases[name] = tuple(values)
        # Per-profile memoization, no storage of whole benchmark histories.
        self.compose = lru_cache(maxsize=1024)(self._compose)

    def _compose(self, mapping, u):
        return tuple(mapping[i] for i in self.steps[u])

    def shortest(self, history, goal="paired"):
        """Return scans, fallback flag and two starts separated by one fewer scan."""
        if not history:
            raise ValueError("A nonempty observed history is required")
        values = self.bases[goal]
        previous = None
        for k in range(len(history) + 1):
            if values.count(values[0]) == len(values):
                return k, False, previous
            if k < len(history):
                previous = values
                values = self.compose(values, history[-1 - k])
        # No suffix gives a guarantee for unknown starts. Caller must know the initial state.
        return len(history), True, previous

    def conflict(self, prefix, k, previous):
        """Certify failure of a shorter cut by two actual prefixes and a future Q difference."""
        if k == 0:
            return None
        suffix = tuple(prefix[len(prefix) - k + 1:])
        return self.separate(suffix, previous)

    def separate(self, suffix, values):
        """Witness dependence on the unknown state before this retained suffix."""
        mismatch = next((j for j, x in enumerate(values) if x != values[0]), None)
        if mismatch is None:
            raise ValueError("All starts agree on this suffix")
        a, b = self.states[0], self.states[mismatch]
        left, right = self.engine.histories[a], self.engine.histories[b]
        x, y = self.machine.run(left + tuple(suffix)), self.machine.run(right + tuple(suffix))
        return dict(starts=(left, right), retained=len(suffix), **self.distinguish(x, y))

    def distinguish(self, x, y):
        for side in ("original", "migrated"):
            if side == "migrated":
                x, y = self.machine.migrate(x, self.policy), self.machine.migrate(y, self.policy)
            if self.engine.full[x] != self.engine.full[y]:
                w = self.machine.witness(x, y)
                if not w or self.machine.replay(x, y, w) != len(w):
                    raise ValueError("Suffix conflict failed replay")
                return dict(side=side, witness=w)
        raise ValueError("No counterexample for the proposed shorter cut")
