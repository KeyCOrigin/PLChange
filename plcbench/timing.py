"""Synthetic, discrete, external PLC observers. One hot switch, no device runtime."""
from collections import deque
from functools import lru_cache
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from .tickets import CODES
from .workspace import read, write, sha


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


@lru_cache(None)
def bank(cold):
    # Public probes. No hidden target or counterexample oracle is used to construct them.
    words = set()
    for n in (1,2,3,4,5,6,8,9,10):
        for bit in "01":
            other = str(1-int(bit))
            for w in [bit*n, (bit+other)*n, (bit*2+other)*n]:
                w = w[:n]
                words.add("|"+w)
                if not cold:
                    for pos in (1,n//2,n-1):
                        if 0 < pos < n:
                            words.add(w[:pos]+"|"+w[pos:])
    return tuple(sorted(words, key=lambda s:(len(s),s)))


@lru_cache(None)
def observation(code, word):
    return timeline(code, word)[-1]


@lru_cache(None)
def split_probe(remaining, cold):
    best = None
    for word in bank(cold):
        ones = sum(observation(code,word) for code in remaining)
        if 0 < ones < len(remaining):
            key = (max(ones,len(remaining)-ones), len(word), word)
            if best is None or key<best:
                best = key
    return best[-1] if best else None


@lru_cache(None)
def partition(remaining, left, writes, cold):
    """Predict the split using public hypotheses only. Score by worst residual set.

    A predicted failing edit reveals one witnessed bit. Other inputs are not
    inferred from the verifier's traversal order. Passing ends the episode.
    """
    predictions = {}
    def keep(word, value):
        if (word,value) not in predictions:
            predictions[word,value] = sum(observation(c,word) == value for c in remaining)
        return predictions[word,value]
    choices = []
    if left > 1:
        word = split_probe(remaining,cold)
        if word:
            a,b = keep(word,0),keep(word,1)
            choices.append((max(a,b), a*a+b*b, 1, "probe", word))
    for proposed in remaining:
        sizes = []
        for possible in remaining:
            reply = verify(proposed,possible,cold)
            size = 0 if reply["ok"] else keep(reply["trace"],reply["want"])
            if size and writes == 3:
                size = len(remaining) + 1
            sizes.append(size)
        choices.append((max(sizes),sum(sizes),0,"write",proposed))
    return min(choices)[-2:]


def policy(remaining, prior, probes, left, writes, strategy, cold):
    if not remaining:
        return "stop", None
    if len(remaining)==len(CODES) and not probes and not writes and prior is None:
        return "invalid", None
    if prior in remaining:
        return "write", prior
    if strategy == "partition":
        return partition(tuple(remaining), left, writes, cold)
    cap = min(4-writes, left)
    if ((strategy=="dynamic" and len(remaining)>cap and left>2)
            or (strategy=="fixed" and probes<2 and left>1)):
        word = split_probe(tuple(remaining),cold)
        if word:
            return "probe", word
    # Stable, label-independent ordering. Prefer small Hamming distance to the proposed contract.
    key = lambda c: sum(a!=b for a,b in zip(c,prior)) if prior else 0
    return "write", min(remaining,key=key)


def episode(target, prior="", strategy="dynamic", feedback=True, cold=False, steps=6):
    """The policy only sees surviving hypotheses and public hints, never the target."""
    if (target not in CODES or (prior not in (None,"") and prior not in CODES)
            or not 1 <= steps <= 6 or strategy not in ("dynamic","fixed","write","partition")):
        raise ValueError("Unknown code, budget or strategy")
    remaining = list(CODES)
    events, probes, writes, scans = [], 0, 0, 0
    with TemporaryDirectory() as tmp:
        for t in range(steps):
            kind, choice = policy(remaining, prior, probes, steps-t, writes, strategy, cold)
            e = dict(action=kind, choice=choice, possible=len(remaining))
            events.append(e)
            if kind=="invalid":
                prior = ""
                continue
            if kind=="stop":
                break
            if kind=="probe":
                probes += 1
                word = choice
                y = expected(target,word)
                e["answer"] = y
            else:
                writes += 1
                path = Path(tmp)/f"v{writes}.json"
                write(path,compile_monitor(choice))
                cfg = read(path)
                actual, = [c for c in CODES if compile_monitor(c)==cfg]
                e["digest"] = sha(path.read_bytes())
                proof = verify(actual, target, cold)
                e["proof"] = proof
                if proof["ok"]:
                    e["full_acceptance"] = verify(actual, target)["ok"]
                    break
                remaining.remove(actual)
                if not feedback:
                    if writes==4:
                        break
                    continue
                word, y = proof["trace"], proof["want"]
            scans += len(word)-1
            remaining = [c for c in remaining if observation(c,word)==y]
            if target not in remaining:
                raise ValueError("Observable feedback removed the true hypothesis")
            if writes==4:
                break
    return dict(passed=events[-1].get("full_acceptance",False), writes=writes,
                probes=probes, observed_ticks=scans, events=events)
