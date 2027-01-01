"""Condition the stage hypothesis set on one received log before buying extra evidence."""
import json
import sys

from ..audit.common import read_rows
from ..audit.exp108 import BASE, pack
from ..core.data import dump
from .active import plan, follow

SOURCES = ("backup", "original", "time")


def readings(w):
    row = {f"time@{i}": t for i, t in enumerate(w["times"])}
    for source, key in (("backup", "replica"), ("original", "original")):
        for i, word in enumerate(w[key]):
            for k in (0, 1):
                row[f"{source}.q{k}@{i}"] = (int(word) >> k) & 1
    return row


def columns_for(worlds, sources):
    if not isinstance(sources, (list, tuple)) or not set(sources) <= set(SOURCES):
        raise ValueError("Unknown source")
    rows = [readings(w) for w in worlds]
    return {name: [r[name] for r in rows] for name in rows[0]
            if name.split(".")[0].split("@")[0] in sources} if rows else {}


def query(group, observed, errors=1, sources=SOURCES, given=None, costs=None, limit=100000):
    if type(errors) is not int or not 0 <= errors <= 32:
        raise ValueError("Bad error allowance")
    given = {} if given is None else given
    if not isinstance(given, dict) or any(type(v) is not int for v in given.values()):
        raise ValueError("Expected integer observations")
    word = pack(observed)
    compatible = [w for w in group["worlds"] if (pack(w["replica"]) ^ word).bit_count() <= errors]
    if not compatible:
        return dict(status="inconsistent", candidates=0)
    columns = columns_for(compatible, sources)
    if not set(given) <= set(columns):
        raise ValueError("Unknown or unavailable reading")
    keep = [i for i in range(len(compatible)) if all(columns[k][i] == v for k, v in given.items())]
    labels = [compatible[i]["stage"] for i in keep]
    visible = {name: [col[i] for i in keep] for name, col in columns.items()}
    result = plan(labels, visible, costs, limit=limit)
    if "witness" in result:
        result["conflict"] = [compatible[keep[i]] for i in result.pop("witness")]
    if result["status"] == "planned":
        result["min_worst_cost"] = result.pop("cost")
        result.update(follow(result["tree"], {}))
    return dict(result, candidates=len(labels)) if labels else dict(status="inconsistent", candidates=0)


if __name__ == "__main__":
    try:
        data = json.load(sys.stdin)
        identifier = data.pop("case")
        group = next(g for g in read_rows(BASE/"groups.jsonl.gz") if g["case"] == identifier)
        print(dump(query(group, **data)))
    except (TypeError, KeyError, ValueError, AttributeError, StopIteration) as e:
        sys.exit(f"Invalid incident record: {e}")
