"""Exact integer-clock reachability on a finite, shared, two-path observation window."""
import json
import sys


def tick(kind, pt, age, level, delta):
    """None is idle, -1 arms TOF. A trigger scan never completes, including at PT=0."""
    if kind == "TON":
        if not level:
            return None, 0
        if age is None:
            return 0, 0
        age = min(pt, age + delta)
        return age, int(age == pt)
    if kind != "TOF":
        raise ValueError("Expected TON or TOF")
    if level:
        return -1, 1
    if age is None:
        return None, 0
    if age == -1:
        return 0, 1
    age = min(pt, age + delta)
    return age, int(age < pt)


def trace(row, times):
    """Replay a known schedule. Report first mismatch in one-based suffix scans."""
    prefix, suffix = row["prefix"], row["suffix"]
    if len(times) != len(prefix) + len(suffix) or not times or times[0] != 0:
        raise ValueError("Supply all timestamps relative to scan zero")
    q, left, right = [], [], []
    a = b = None
    for i, u in enumerate(prefix + suffix):
        d = times[i] - times[i-1] if i else 0
        if i and d <= 0:
            raise ValueError("Timestamps must increase")
        a, y = tick(row["block"], row["pt_ms"], a, u, d)
        if i < len(prefix):
            q.append(str(y))
        else:
            b, z = tick(row["block"], row["pt_ms"], b, u, d)
            left.append(str(y))
            right.append(str(z))
    first = next((i for i, (x, y) in enumerate(zip(left, right), 1) if x != y), 0)
    return dict(times=list(times), q="".join(q), left="".join(left), right="".join(right), first=first)


def bounds(x, minimum):
    if (not isinstance(x, (list, tuple)) or len(x) != 2 or any(type(v) is not int for v in x)
            or x[0] < minimum or x[0] > x[1]):
        raise ValueError("Bad time interval")
    return x


def analyze(row, limit=500000):
    """Unknown timestamps use null. Paths merge only with identical future-relevant keys."""
    allowed = {"prefix", "suffix", "block", "pt_ms", "windows", "gap", "q", "policy"}
    if not isinstance(row, dict) or set(row) - allowed:
        raise ValueError("Unexpected request fields")
    pre, post, kind, pt = (row.get(k) for k in ("prefix", "suffix", "block", "pt_ms"))
    if (kind not in ("TON", "TOF") or row.get("policy", "reset") != "reset"
            or type(pt) is not int or pt < 0):
        raise ValueError("Only timer reset with nonnegative integer PT is supported")
    if not all(isinstance(w, list) and w and all(type(x) is int and x in (0, 1) for x in w)
               for w in (pre, post)):
        raise ValueError("Two nonempty binary words required")
    n = len(pre) + len(post)
    windows = row.get("windows", [None]*n)
    obs = row.get("q", "?"*len(pre))
    if (not isinstance(windows, list) or len(windows) != n or not isinstance(obs, str)
            or len(obs) != len(pre) or set(obs)-set("01?")):
        raise ValueError("Bad window or prefix Q length")
    for w in windows:
        if w is not None:
            bounds(w, 0)
    lo, hi = bounds(row.get("gap"), 1)
    if type(limit) is not int or limit < 1:
        raise ValueError("Positive exploration limit required")
    # state -> number of schedules, one linked back-pointer for reconstructing a witness
    current = {(0, None, None, 0): (1, None)}
    cost = peak = 0
    for i, (u, window) in enumerate(zip(pre+post, windows)):
        nxt = {}
        for (t, a, b, first), (weight, path) in current.items():
            start, end = (t + lo, t + hi) if i else (0, 0)
            if window is not None:
                start, end = max(start, window[0]), min(end, window[1])
            for now in range(start, end+1):
                if cost >= limit:
                    return dict(verdict="unresolved", expanded=cost, peak=peak)
                cost += 1
                x, q = tick(kind, pt, a, u, now-t)
                if i < len(pre):
                    if obs[i] not in ("?", str(q)):
                        continue
                    key = now, x, None, 0
                else:
                    y, z = tick(kind, pt, b, u, now-t)
                    key = now, x, y, first or ((i-len(pre)+1) if q != z else 0)
                if key in nxt:
                    total, witness = nxt[key]
                    nxt[key] = total + weight, witness
                else:
                    nxt[key] = weight, (path, now)
        current = nxt
        peak = max(peak, len(current))
        if not current:
            break
    counts, examples = {}, {}
    for (*_, first), (weight, path) in current.items():
        key = str(first)
        counts[key] = counts.get(key, 0) + weight
        if key not in examples:
            times = []
            while path is not None:
                path, t = path
                times.append(t)
            replay = trace(row, times[::-1])
            if replay["first"] != first:
                raise ValueError("Time witness failed replay")
            examples[key] = replay
    total = sum(counts.values())
    equal = counts.get("0", 0)
    verdict = ("inconsistent" if not total else "none" if equal == total
               else "possible" if equal else "necessary")
    return dict(verdict=verdict, schedules=total, first=counts, examples=examples, peak=peak, expanded=cost)


if __name__ == "__main__":
    from ..core.data import dump
    try:
        print(dump(analyze(json.load(sys.stdin))))
    except ValueError as exc:
        sys.exit(str(exc))
