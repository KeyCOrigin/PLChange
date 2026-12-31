"""Synthetic, discrete, external PLC observers. One hot switch, no device runtime."""
from collections import deque
from functools import lru_cache
from itertools import product

CODES = tuple("".join(x) for x in product("RSE", "235", "01", "01"))


def compile_monitor(code):
    if code not in CODES:
        raise ValueError("Unknown monitor")
    mode, n, level, carry = code
    return dict(kind=mode, preset=int(n), active=int(level), preserve=bool(int(carry)))


def step(cfg, state, x):
    """Implementation under test. A previous inactive bit at cold start."""
    count, previous = state
    active = x == cfg["active"]
    if cfg["kind"] == "R" and not active:
        count = 0
    if active and (cfg["kind"] != "E" or not previous):
        count = min(count+1, cfg["preset"])
    return (count, active), int(count >= cfg["preset"])


def expected(code, history):
    """Independent closed form on a concrete input word. No candidate state access."""
    before, after = history.split("|")
    word = (before if code[3] == "1" else "") + after
    active = code[2]
    n = int(code[1])
    if code[0] == "R":
        return int(word.endswith(active*n))
    if code[0] == "S":
        return int(word.count(active) >= n)
    return int(sum(x == active and p != active for p, x in zip("?" + word, word)) >= n)


def ref_step(code, state, x):
    """Independent verifier encoding: remaining events and last raw level."""
    need, prev = state
    event = str(x) == code[2]
    if code[0] == "R" and not event:
        need = int(code[1])
    elif need > 0 and event and (code[0] != "E" or prev != x):
        need -= 1
    return (need, x), int(need == 0)


@lru_cache(None)
def verify(proposed, target, cold=False):
    """Exhaust reachable pairs before/after a single switch. A cold start has empty prefix."""
    cfg = compile_monitor(proposed)
    compile_monitor(target)  # Also reject undefined reference codes.
    origin = (0, False)
    reset = (int(target[1]), -1)
    start = (origin, reset, cold)
    todo = deque([(start, "|" if cold else "")])
    seen = {start}
    visited = set()
    scans = 0
    while todo:
        state, word = todo.popleft()
        if state in visited:
            continue
        visited.add(state)
        a, b, switched = state
        if not switched:
            cut = (a if cfg["preserve"] else origin, b if target[-1]=="1" else reset, True)
            if cut not in visited:
                todo.appendleft((cut,word+"|"))
        for bit in (0,1):
            scans += 1
            lhs, val = step(cfg, a, bit)
            rhs, truth = ref_step(target, b, bit)
            suffix = word + str(bit)
            if switched and val != truth:
                if expected(target,suffix)!=truth or expected(proposed,suffix)!=val:
                    raise ValueError("Concrete replay mismatch")
                return dict(ok=False, tested=scans, trace=suffix, got=val, want=truth)
            new = (lhs, rhs, switched)
            if new not in seen:
                seen.add(new)
                todo.append((new,suffix))
    return dict(ok=True, tested=scans, states=len(visited))


def timeline(code, word):
    cfg, state = compile_monitor(code), (0, False)
    log = []
    for x in word:
        if x == "|":
            if not cfg["preserve"]:
                state = (0,False)
            continue
        state, out = step(cfg, state, int(x))
        log.append(out)
    return log
