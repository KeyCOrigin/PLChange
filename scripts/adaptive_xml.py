"""Budget allocation on the original 168 XML tasks, with an order-leak audit."""
from collections import Counter
from functools import lru_cache
import gzip
from itertools import product
import random

from plcbench.repair_xml import execute, observe, options, predict
from plcbench.workspace import ROOT, dump, read, write
from scripts.build_feeds import OUT, load
from scripts.agent_xml import summarize

DEST = ROOT / "evidence/39-budget"


@lru_cache(None)
def catalog(width, sites, paths):
    public = dict(width=width, sites=sites, paths=paths, versions=[[]])
    vectors = ["".join(x) for x in product("01", repeat=width)]
    def mask(action):
        return sum(predict(public, action, x) << i for i, x in enumerate(vectors))
    choices = [(a, mask(a)) for a in options(public)]
    return vectors, mask([]), choices


def available(obs, infer=False, reverse=False):
    vectors, initial, choices = catalog(obs["width"], tuple(map(tuple, obs["sites"])),
                                        tuple(map(tuple, obs["paths"])))
    known = value = 0
    if infer:
        known = (1 << int(obs["tests"][0][0], 2)) - 1
        value = initial & known
    for bits, y in obs["tests"]:
        bit = 1 << int(bits, 2)
        if known & bit and bool(value & bit) != bool(y):
            return vectors, {}
        known |= bit
        value |= y*bit
    banned = {code for a, code in choices if a in obs["versions"]}
    found = {}
    for a, code in reversed(choices) if reverse else choices:
        if code & known == value and code not in banned:
            found.setdefault(code, a)
    return vectors, found


def pick(obs, policy):
    vectors, pool = available(obs, policy == "order", policy == "reverse")
    if not pool:
        return {"stop": True}
    remaining = obs["turns_left"]
    # Stop probing when every distinct behaviour fits into the remaining edits.
    room = min(remaining, obs["writes_left"])
    if len(pool) > room and obs["probes_left"] and remaining > 2:
        def imbalance(i):
            return abs(len(pool) - 2*sum((x >> i) & 1 for x in pool))
        best = min(range(len(vectors)), key=imbalance)
        return {"probe": [vectors[best]]}
    return {"base": 0, "flip": next(iter(pool.values()))}


def ambiguity(feed, task):
    """Offline change only the order used for the initial witness, with no controller calls."""
    view = observe(feed)
    vectors = feed.vectors()
    wrong = [i for i, v in enumerate(vectors) if feed.wires(v) != task["target"][i]]
    truth = sum(y << i for i, y in enumerate(task["target"]))
    obs = dict(view, versions=[[]])
    scores = {}
    for order, index in [("forward", wrong[0]), ("backward", wrong[-1])] + [
            (str(seed), random.Random(seed).choice(wrong)) for seed in range(16)]:
        obs["tests"] = [[vectors[index], task["target"][index]]]
        strict = available(obs)[1]
        inferred = available(obs, infer=True)[1]
        if truth not in strict:
            raise ValueError("Feasible truth missing")
        scores[order] = [index, len(strict), len(inferred), truth in inferred]
    return scores


def archive(path, payload, save):
    if save:
        path.write_bytes(gzip.compress(payload, mtime=0))
    if gzip.decompress(path.read_bytes()) != payload:
        raise ValueError("Episode drift")


def check(save=False):
    episodes, ambiguity_rows = [], {}
    groups = {x: [] for x in ["limit2", "adaptive", "reverse", "order", "binary"]}
    for t in read(OUT / "tasks.json"):
        raw, feed = load(t)
        ambiguity_rows[t["id"]] = ambiguity(feed, t)
        for group, rows in groups.items():
            policy = None if group == "limit2" else lambda obs: pick(obs, group)
            r = execute(raw, t, group, feedback=group != "binary", chooser=policy)
            episodes.append(r)
            rows.append(r)
    archive(DEST/"traces.jsonl.gz", "".join(dump(r)+"\n" for r in episodes).encode(), save)
    archive(DEST/"order.json.gz", dump(ambiguity_rows).encode(), save)
    stats = {}
    passed = {k: {r["id"] for r in v if r["status"]=="verified"} for k,v in groups.items()}
    for name, rows in groups.items():
        stats[name] = summarize(rows)
        stats[name].update(gained=sorted(passed[name]-passed["limit2"]),
                           lost=sorted(passed["limit2"]-passed[name]),
                           queries=Counter(str(r["probes"]) for r in rows))
        print(name, stats[name]["passed"],stats[name]["writes"],stats[name]["probes"],
              len(stats[name]["gained"]),len(stats[name]["lost"]))
    stats["ambiguity"] = {}
    for selector, keys in [("forward", ["forward"]), ("backward", ["backward"]),
                           ("random", [str(i) for i in range(16)])]:
        group = [a[k] for a in ambiguity_rows.values() for k in keys]
        stats["ambiguity"][selector] = dict(total=len(group), truth_removed=sum(not r[3] for r in group),
                                             explicit=sum(r[1] for r in group), inferred=sum(r[2] for r in group))
    print(stats["ambiguity"])
    if save:
        write(DEST/"report.json", stats)
    if read(DEST/"report.json") != stats:
        raise ValueError("Summary drift")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    check(p.parse_args().save)
