"""Query one offline v1 scan log. Input is a JSON object, or --id selects an archived input."""
import argparse
from functools import lru_cache
import json
import sys

from ..audit.common import archive, digest
from ..core.data import dump, read
from ..native.graph import BASE, config, load_graphs
from .sensors import BITS, read_field, recommend
from .uncertain import ObservationIndex


@lru_cache(None)
def catalog():
    if digest(BASE / "graphs.jsonl.gz") != read(BASE / "digests.json")["graphs.jsonl.gz"]:
        raise ValueError("Graph integrity check failed")
    return load_graphs()


@lru_cache(None)
def index_for(cfg):
    return ObservationIndex(catalog()[cfg])


def inspect(record):
    """Inputs and any Q bits are trusted. Only optional snapshot reads have a fault budget."""
    if not isinstance(record, dict):
        raise ValueError("Expected an observation object")
    allowed = {"block", "prefix", "PV", "outer", "pt_ms", "scan_ms", "policy", "q", "reads",
               "max_faults", "fixed_period", "times_ms"}
    if set(record) - allowed:
        raise ValueError("Unexpected observation field")
    if not isinstance(record.get("block"), str) or not isinstance(record.get("policy"), str):
        raise ValueError("Both block and policy are required")
    for name in ("PV", "outer", "pt_ms", "scan_ms", "max_faults"):
        if name in record and (type(record[name]) is not int or record[name] < 0):
            raise ValueError(f"Expected a nonnegative integer for {name}")
    counter = record["block"] in ("CTU", "CTD")
    if counter and not {"outer", "PV"} <= record.keys():
        raise ValueError("Specify PV and outer explicitly")
    cfg = config(record)
    policy = record["policy"]
    if cfg not in catalog() or policy not in catalog()[cfg].cuts[catalog()[cfg].initial]:
        return dict(answer="unsupported", reason="profile_or_policy")
    index = index_for(cfg)
    word = record.get("prefix")
    if not isinstance(word, list) or not word or any(type(u) is not int for u in word):
        raise ValueError("Need a nonempty list of integer scan inputs")
    times = record.get("times_ms")
    if times is not None:
        if (not isinstance(times, list) or len(times) != len(word)
                or any(type(t) is not int or t < 0 for t in times)
                or any(x >= y for x, y in zip(times, times[1:]))):
            raise ValueError("Invalid scan timestamps")
        if cfg[-1] and any(y - x != cfg[-1] for x, y in zip(times, times[1:])):
            return dict(answer="unsupported", reason="nonuniform_clock")
    if cfg[-1] and record.get("fixed_period") is not True:
        return dict(answer="unsupported", reason="fixed_period_required")
    q = record.get("q")
    if q is not None and not isinstance(q, str):
        raise ValueError("Expected a string of 0, 1 and ?")
    candidates = index.observe(word, q)
    observations = record.get("reads", [])
    if (not isinstance(observations, list) or (observations and not counter)
            or any(not isinstance(r, list) or len(r) != 2 or r[0] not in BITS or
                   type(r[1]) is not int or r[1] not in (0, 1) for r in observations)):
        raise ValueError("Expected counter reads such as [[\"m\",1]]")
    budget = record.get("max_faults", 0)
    costs = {s: sum(read_field(s, cfg[2], f) != v for f, v in observations) for s in candidates}
    feasible = {s: origin for s, origin in candidates.items() if costs[s] <= budget}
    answer = index.decide(feasible, policy)
    answer.update(log_candidates=len(candidates), remaining=len(feasible), max_faults=budget,
                  min_faults=min(costs.values(), default=None))
    if answer["answer"] == "inconsistent":
        answer["reason"] = "sensor_conflict" if candidates else "impossible_output_log"
    if answer["answer"] == "unknown" and counter:
        # A hypothetical *trusted* extra measurement, not an endorsement of any sensor.
        answer["trusted_options"] = recommend(index, feasible, policy)["minimal"]
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", help="Use only the configuration and prefix from the v1 micro input")
    parser.add_argument("--q", help="One 0/1/? per known scan, used with --id")
    parser.add_argument("--read", action="append", default=[], help="A boundary bit, e.g. m=1")
    parser.add_argument("--max-faults", type=int, default=0)
    parser.add_argument("--fixed-period", action="store_true")
    args = parser.parse_args()
    try:
        if args.id:
            item = next((r for r in archive("data/micro") if r["id"] == args.id), None)
            if item is None:
                raise ValueError("Unknown v1 id")
            request = {k: item[k] for k in ("block", "PV", "outer", "pt_ms", "scan_ms", "policy", "prefix")
                       if k in item}
            reads = []
            for pair in args.read:
                name, value = pair.split("=")
                reads.append([name, int(value)])
            request.update(q=args.q, reads=reads, max_faults=args.max_faults, fixed_period=args.fixed_period)
        else:
            if args.q is not None or args.read or args.max_faults or args.fixed_period:
                parser.error("Without --id, supply all parameters in the JSON input")
            request = json.load(sys.stdin)
        print(dump(inspect(request)))
    except ValueError as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
