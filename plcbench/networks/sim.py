"""Independent Boolean evaluation and timed calls on closed two-block slices."""
from random import Random
from ..verification.interval import tick


def logic(tree, signals, outputs):
    op, a, *rest = tree
    if op == "q":
        return outputs[a]
    if op == "port":
        return (signals >> a) & 1
    if op == "literal":
        return a
    left = logic(a, signals, outputs)
    if op == "not":
        return 1 - left
    right = logic(rest[0], signals, outputs)
    return {"and": left & right, "or": left | right, "xor": left ^ right}[op]


def simulate(net, signals, times, cut, mask, disconnect=False):
    if len(signals) != len(times) or not 0 < cut < len(times):
        raise ValueError("Bad trace")
    memory = [None, None]
    outputs = [0, 0]
    digits = []
    for i, (word, now) in enumerate(zip(signals, times)):
        dt = now-times[i-1] if i else 0
        if i and dt <= 0:
            raise ValueError("Non-increasing time")
        if i == cut:
            for k in range(2):
                if mask & (1 << k):
                    memory[k], outputs[k] = None, 0
        for k, (kind, pt, tree) in enumerate(net["blocks"]):
            u = logic(tree, word, (0, outputs[1]) if disconnect and k == 1 else outputs)
            if kind in ("ton", "tof"):
                memory[k], outputs[k] = tick(kind.upper(), pt, memory[k], u, dt)
            elif kind in ("r_trig", "f_trig"):
                active = u if kind == "r_trig" else 1-u
                outputs[k] = int(active and not memory[k])
                memory[k] = active
            else:
                raise ValueError("Unknown block")
        digits.append(str(outputs[0] + 2*outputs[1]))
    return "".join(digits)


def probes(net):
    n, width = 16, net["ports"]
    all_high = (1 << width)-1
    rng = Random(100319)
    periods = (20, max(1, (max(row[1] for row in net["blocks"])+2)//3))
    for i, dt in enumerate(dict.fromkeys(periods)):
        words = [[0]*n, [all_high]*n, [all_high*(j % 2) for j in range(n)],
                 [all_high * int(1 <= j <= 10) for j in range(n)],
                 [all_high * int(4 <= j <= 7) for j in range(n)]]
        words += [[(1 << bit)*int(2 <= j <= 11) for j in range(n)] for bit in range(width)]
        words += [[rng.randrange(1 << width) for _ in range(n)] for _ in range(8)]
        for j, word in enumerate(dict.fromkeys(map(tuple, words))):
            yield dict(probe=f"{i}-{j}", signals=list(word), times=[dt*k for k in range(n)], cut=8)


def difference(x, y, cut, bit=2):
    return next((j for j, (a, b) in enumerate(zip(x[cut:], y[cut:], strict=True), 1)
                 if (int(a) ^ int(b)) & bit), 0)
