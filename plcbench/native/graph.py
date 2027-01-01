"""Portable playback of frozen native transitions. No imports from the Python simulator."""
from collections import deque
from functools import lru_cache

from ..audit.common import read_rows
from ..core.data import ROOT

BASE = ROOT / "evidence/91-native/capture"
KINDS = ("CTU", "CTD", "RS", "SR", "TON", "TOF")
POLICIES = ("full", "reset", "reset_counter", "cv_only", "drop_outer", "drop_both_edges")


def config(r):
    return r["block"], r.get("outer", 0), r.get("PV", 0), r.get("pt_ms", 0), r.get("scan_ms", 0)


def first(left, right):
    if len(left) != len(right):
        raise ValueError("Unequal trace lengths")
    return next((i for i, (x, y) in enumerate(zip(left, right), 1) if x != y), 0)


class Graph:
    def __init__(self, obj):
        self.cfg = tuple(obj["cfg"])
        self.initial = tuple(obj["initial"])
        self.alphabet = range(2 if self.cfg[-1] else 4)
        self.moves, self.cuts = {}, {}
        for r in obj["states"]:
            s = tuple(r["state"])
            self.moves[s] = [(tuple(t), q) for t, q in r["moves"]]
            self.cuts[s] = {k: tuple(t) for k, t in r["cuts"].items()}
        if len(self.moves) != len(obj["states"]):
            raise ValueError("Duplicate native state")

    def step(self, s, u):
        if u not in self.alphabet:
            raise ValueError("Unknown signal")
        return self.moves[s][u]

    def migrate(self, s, policy):
        return self.cuts[s][policy]

    def run(self, word, state=None):
        s = self.initial if state is None else state
        outputs = []
        for u in word:
            s, q = self.step(s, u)
            outputs.append(str(q))
        return s, "".join(outputs)

    def trace(self, prefix, policy, suffix):
        s, q = self.run(prefix)
        alt = self.migrate(s, policy)
        return dict(q=q, before=s, after=alt, left=self.run(suffix, s)[1], right=self.run(suffix, alt)[1])

    @lru_cache(maxsize=32768)
    def witness(self, s, alt):
        queue = deque([(s, alt, ())])
        seen = {(s, alt)}
        while queue:
            x, y, w = queue.popleft()
            for u in self.alphabet:
                a, p = self.moves[x][u]
                b, q = self.moves[y][u]
                if p != q:
                    return w + (u,)
                if a != b and (a, b) not in seen:
                    queue.append((a, b, w + (u,)))
                    seen.add((a, b))
        return ()


def load_graphs(base=BASE):
    return {tuple(r["cfg"]): Graph(r) for r in read_rows(base / "graphs.jsonl.gz")}
