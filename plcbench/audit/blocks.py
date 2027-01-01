"""Independent executable interpretation of the v1 micro profile, in scan units.

This intentionally follows the archive, including zero-initialized CTD and the
trigger scan at age zero. It does not describe all vendor runtimes.
"""
from collections import deque
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Block:
    name: str
    pv: int = 0
    outer: int = 0
    pt_ms: int = 0
    scan_ms: int = 0

    @classmethod
    def from_row(cls, row):
        name = row["block"]
        if name in ("CTU", "CTD"):
            return cls(name, row["PV"], row["outer"])
        if name in ("TON", "TOF"):
            return cls(name, pt_ms=row["pt_ms"], scan_ms=row["scan_ms"])
        if name in ("RS", "SR"):
            return cls(name)
        raise ValueError(name)

    @property
    def initial(self):
        # Timers use -1 for initial/idle, -2 for armed TOF, else scans remaining.
        return (-1,) if self.scan_ms else (0, 0, 0)

    @property
    def alphabet(self):
        return range(2 if self.scan_ms else 4)

    @lru_cache(maxsize=65536)
    def step(self, state, signal):
        if signal not in self.alphabet:
            raise ValueError("Invalid scan input")
        if self.scan_ms:
            active = int(self.name == "TON")
            if signal != active:
                return (-2 if self.name == "TOF" else -1,), signal
            remaining, = state
            if remaining == -1 and self.name == "TOF":
                # TOF must have seen a high input before a falling edge.
                return (-1,), 0
            if remaining < 0:
                ticks = max(1, (self.pt_ms + self.scan_ms - 1) // self.scan_ms)
                return (ticks,), 1 - active
            left = max(0, remaining - 1)
            return (left,), active if left == 0 else 1 - active

        value, memory, last = state
        bit, reset = signal & 1, signal >> 1
        if self.name in ("RS", "SR"):
            q = int((not reset and (bit or value)) if self.name == "RS"
                    else (bit or (not reset and value)))
            return (q, 0, 0), q

        pulse = bit and not last
        up = self.name == "CTU"
        if reset:
            value = 0 if up else self.pv
        elif pulse and not memory:
            value = min(self.pv, value + 1) if up else max(0, value - 1)
        return (value, int(pulse), bit * self.outer), int(value == (self.pv if up else 0))

    def run(self, prefix):
        state = self.initial
        for signal in prefix:
            state, _ = self.step(state, signal)
        return state

    def migrate(self, state, policy):
        if policy == "full":
            return state
        if policy == "reset":
            return self.initial
        value, memory, outer = state
        return {"reset_counter": (0, 0, outer), "cv_only": (value, 0, outer),
                "drop_outer": (value, memory, 0), "drop_both_edges": (value, 0, 0)}[policy]

    def replay(self, left, right, inputs):
        for scan, signal in enumerate(inputs, 1):
            left, a = self.step(left, signal)
            right, b = self.step(right, signal)
            if a != b:
                return scan
        return 0

    @lru_cache(maxsize=32768)
    def witness(self, left, right):
        """Shortest common continuation producing different Q, or () after closure."""
        pending = deque([(left, right, ())])
        seen = {(left, right)}
        while pending:
            a, b, path = pending.popleft()
            if a == b:
                continue
            for signal in self.alphabet:
                x, p = self.step(a, signal)
                y, q = self.step(b, signal)
                if p != q:
                    return path + (signal,)
                if x != y and (x, y) not in seen:
                    seen.add((x, y))
                    pending.append((x, y, path + (signal,)))
        return ()


def solve(row):
    block = Block.from_row(row)
    before = block.run(row["prefix"])
    after = block.migrate(before, row["policy"])
    witness = block.witness(before, after)
    return dict(before=before, after=after, witness=witness, earliest=len(witness),
                label="risk" if witness else "preserved")
