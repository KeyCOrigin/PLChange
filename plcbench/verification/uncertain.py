"""Reason over all ordinary reachable starts of a frozen finite scan graph."""
from collections import deque
from functools import lru_cache

from .state import classes


class ObservationIndex:
    """One cut after the observed log. A blank output bit is represented by '?'."""

    def __init__(self, graph):
        self.graph = graph
        self.paths = {graph.initial: ()}
        todo = deque([graph.initial])
        while todo:
            s = todo.popleft()
            for u in graph.alphabet:
                dest, _ = graph.step(s, u)
                if dest not in self.paths:
                    self.paths[dest] = self.paths[s] + (u,)
                    todo.append(dest)
        _, self.full, _ = classes(graph, graph.moves)
        self.compare = lru_cache(None)(self._compare)

    def observe(self, word, outputs=None):
        if outputs is None:
            outputs = "?" * len(word)
        if len(word) != len(outputs) or set(outputs) - set("01?"):
            raise ValueError("Supply one 0/1/? output per scan")
        candidates = {s: s for s in self.paths}
        for u, observed in zip(word, outputs):
            if u not in self.graph.alphabet:
                raise ValueError("Invalid input")
            next_states = {}
            for s, origin in candidates.items():
                dest, q = self.graph.step(s, u)
                if observed == "?" or int(observed) == q:
                    next_states.setdefault(dest, origin)
            candidates = next_states
        return candidates

    def _compare(self, state, policy):
        other = self.graph.migrate(state, policy)
        pair = self.full[state], self.full[other]
        witness = self.graph.witness(state, other)
        if (pair[0] != pair[1]) != bool(witness):
            raise ValueError("Partition and graph search disagree")
        if witness:
            left = self.graph.run(witness, state)[1]
            right = self.graph.run(witness, other)[1]
            if left[:-1] != right[:-1] or left[-1] == right[-1]:
                raise ValueError("Wrong witness")
        return pair, witness

    def decide(self, candidates, policy, measured=None):
        """Optional measurements are indexed fields of the state immediately before the cut."""
        measured = {} if measured is None else measured
        if any(i not in range(len(self.graph.initial)) for i in measured):
            raise ValueError("Unknown field index")
        examples, classes_seen, counts = {}, set(), dict(risk=0, preserved=0)
        for state, origin in candidates.items():
            if any(state[i] != value for i, value in measured.items()):
                continue
            pair, witness = self.compare(state, policy)
            label = "risk" if witness else "preserved"
            counts[label] += 1
            classes_seen.add(pair)
            if label not in examples:
                examples[label] = dict(prelude=self.paths[origin], state=state,
                                       after=self.graph.migrate(state, policy), witness=witness)
        answer = ("inconsistent" if not examples else "unknown" if len(examples) > 1
                  else next(iter(examples)))
        return dict(answer=answer, counts=counts, behaviors=len(classes_seen), examples=examples)
