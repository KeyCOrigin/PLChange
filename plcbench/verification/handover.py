"""Offline attribution for a reported sink difference and one uncertain sample time."""
from itertools import combinations
import json
import sys

from ..core.data import dump
from ..native.networks import networks
from ..networks.sim import difference, simulate


def validate(row, net):
    words, cut, pos = row["signals"], row["cut"], row["position"]
    if (type(cut) is not int or type(pos) is not int or not isinstance(words, list)
            or not 0 < cut < len(words) <= 512 or not 0 < pos < len(words)
            or any(type(x) is not int or not 0 <= x < (1 << net["ports"]) for x in words)):
        raise ValueError("Invalid word, cut or uncertain position")
    if not isinstance(row["times"], list) or len(row["times"]) != 2:
        raise ValueError("Expected two clocks")
    a, b = row["times"]
    for ts in (a, b):
        if (not isinstance(ts, list) or len(ts) != len(words)
                or any(type(t) is not int or not 0 <= t < 2**31 for t in ts)
                or ts[0] or any(t >= u for t, u in zip(ts, ts[1:]))):
            raise ValueError("Invalid clock")
    if [i for i in range(len(a)) if a[i] != b[i]] != [pos]:
        raise ValueError("Expected one uncertain sample")


def worlds(row, net):
    cut = row["cut"]
    for i, times in enumerate(row["times"]):
        paths = [simulate(net, row["signals"], times, cut, mask) for mask in (0, 1, 2)]
        for stage in (0, 1):
            original, replica = paths[0], paths[1+stage]
            first = difference(original, replica, cut)
            if first:
                yield dict(clock=i, stage=stage, first=first, time_ms=times[row["position"]],
                           original=original, replica=replica)


def readings(world):
    return dict(first=world["first"], time_ms=world["time_ms"],
                **{f"q{k}@{i}": (int(d) >> k) & 1 for i, d in enumerate(world["replica"]) for k in (0, 1)})


def resolve(row, net, observed=None, error_ms=0):
    """Possible explanations. A question works iff opposite-stage answer sets are disjoint."""
    if type(error_ms) is not int or error_ms < 0:
        raise ValueError("Require nonnegative integer time tolerance")
    if observed is None:
        observed = {}
    validate(row, net)
    allowed = {"time_ms", "first"} | {f"q{k}@{i}" for i in range(len(row["signals"])) for k in (0, 1)}
    if (not isinstance(observed, dict) or not set(observed) <= allowed
            or any(type(x) is not int for x in observed.values())):
        raise ValueError("Invalid observation")
    kept, values = [], []
    for world in worlds(row, net):
        fields = readings(world)
        if all(abs(fields[k]-x) <= (error_ms if k == "time_ms" else 0) for k, x in observed.items()):
            kept.append(world)
            values.append(fields)
    stages = sorted({w["stage"] for w in kept})
    status = ("inconsistent", "identified", "unresolved")[len(stages)]
    singles, pair = [], None
    if len(stages) > 1:
        edges = [(i, j) for i, j in combinations(range(len(kept)), 2)
                 if kept[i]["stage"] != kept[j]["stage"]]
        separating = {}
        for k in values[0]:
            gap = 2*error_ms if k == "time_ms" else 0
            bits = sum(1 << b for b, (i, j) in enumerate(edges) if abs(values[i][k]-values[j][k]) > gap)
            if bits:
                separating.setdefault(bits, k)
            if bits == (1 << len(edges))-1:
                singles.append(k)
        if not singles:
            pair = next(([separating[a], separating[b]] for a, b in combinations(separating, 2)
                         if a | b == (1 << len(edges))-1), None)
    return dict(status=status, stages=stages, compatible=kept, single_readings=singles, pair=pair)


def analyze(data):
    _, nets = networks()
    row = data.get("record", data)
    allowed = {"key", "case", "cut", "signals", "times", "position"}
    options = {"observed", "error_ms"}
    if "record" in data:
        if set(data) - options - {"record"}:
            raise ValueError("Unknown option")
    else:
        allowed |= options
    if set(row) - allowed:
        raise ValueError("Unknown record field")
    return resolve(row, nets[row["key"]], data.get("observed"), data.get("error_ms", 0))


if __name__ == "__main__":
    try:
        print(dump(analyze(json.load(sys.stdin))))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        sys.exit(f"Invalid record: {exc}")
