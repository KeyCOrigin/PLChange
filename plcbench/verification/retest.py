"""Bounded, repeatable offline retests of the same unknown stage reset."""
from itertools import product

from ..networks.sim import simulate


def menu(net, length=9):
    pt, high = net["blocks"][0][1], max(r[1] for r in net["blocks"])
    if net["ports"] > 2 or length > 12:
        raise ValueError("Retest space exceeds explicit bounds")
    periods = sorted({20, (pt+2)//3, (pt+1)//2, pt, high} - {0})
    words = range(1 << net["ports"])
    for n in range(2, length+1):
        for dt, cut, x, y in product(periods, range(1, n), words, words):
            yield dict(probe=f"{n}-{dt}-{cut}-{x}-{y}", cut=cut, signals=[x]*cut+[y]*(n-cut),
                       times=[dt*i for i in range(n)], dt=dt, scans=n)


def clocks(ts):
    yield ts
    for i, d in product(range(1, len(ts)), (-1, 1)):
        value = ts.copy()
        value[i] += d
        if all(a < b for a, b in zip(value, value[1:])):
            yield value


def variants(net):
    for job in menu(net):
        for i, ts in enumerate(clocks(job["times"])):
            yield dict(job, probe=job["probe"]+"_"+str(i), base=job["probe"], times=ts)


def encode(path, sink):
    return sum((int(word) >> 1 if sink else int(word)) << (i*(1 if sink else 2))
               for i, word in enumerate(path))


def distance(paths, cut, sink):
    words = [{encode(p[stage][cut:], sink) for p in paths} for stage in (1, 2)]
    return min((x ^ y).bit_count() for x, y in product(*words))


def measure(job, paths):
    return dict(job, scores={view: {name: distance(data, job["cut"], sink)
                                    for name, sink in (("both", False), ("sink", True))}
                             for view, data in (("nominal", paths[:1]), ("shift", paths))})


def choose(table, *, time="shift", channels="both", errors=1, period=None):
    if type(errors) is not int or errors < 0:
        raise ValueError("Invalid fault budget")
    return next((r for r in table if (period is None or period == r["dt"])
                 and r["scores"][time][channels] > 2*errors), None)


def diagnose(net, job, observed=None, *, channels="both", errors=1, time="shift"):
    if (type(errors) is not int or errors < 0 or time not in ("shift", "nominal")
            or channels not in ("both", "sink")):
        raise ValueError("Invalid experiment")
    sink = channels == "sink"
    if observed is not None and (not isinstance(observed, str) or len(observed) != len(job["times"])-job["cut"]
                                  or set(observed) - set("01" if sink else "0123")):
        raise ValueError("Invalid cut suffix")
    candidates = {}
    for k in (0, 1):
        predictions = set()
        for ts in clocks(job["times"]) if time == "shift" else [job["times"]]:
            trace = simulate(net, job["signals"], ts, job["cut"], 1 << k)[job["cut"]:]
            predictions.add("".join(str(int(x) >> 1) for x in trace) if sink else trace)
        candidates[k] = sorted(predictions)
    if observed is None:
        return candidates
    labels = [k for k, options in candidates.items() if any(
        sum((int(a)^int(b)).bit_count() for a, b in zip(v, observed)) <= errors for v in options)]
    return dict(status=("inconsistent", "identified", "unresolved")[len(labels)], stages=labels)
