"""Evaluate proposed tests without revealing the shared preset assignment."""
import argparse
from collections import Counter
import sys

from ..core.data import ROOT, write
from ..networks.chains import instantiate
from ..networks.sim import probes
from ..networks.study import SEEN, HOLDOUT, compiled, expand, traces
from ..verification.campaign import responses
from ..verification.latent import identify, replay
from ..verification.retest import clocks
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native

BASE = ROOT/"evidence/120-presets"


def tasks():
    nets, items = {}, []
    for label, src in (("previous", SEEN), ("recent", HOLDOUT)):
        for key, t in sorted(expand(src)[1].items()):
            if not t["symbolic"]:
                continue
            values = list(instantiate(t["net"]))
            if len(values) != 3:
                raise ValueError("Changed assignment set")
            versions = []
            for i, (_, net) in enumerate(values):
                name = f"{label}-{key}-{i}"
                versions.append(name)
                nets[name] = net
            choices = {}
            for _, net in values:
                for job in probes(net):
                    tag = ".".join(map(str, [job["times"][1], *job["signals"]]))
                    choices[tag] = dict(job, probe=tag)
            items.append(dict(key=key, batch=label, versions=versions, choices=choices))
    return nets, items


def native(out):
    nets, items = tasks()
    menus = {n: t["choices"] for t in items for n in t["versions"]}

    def jobs(k, net):
        for tag, job in menus[k].items():
            for i, ts in enumerate(clocks(job["times"])):
                yield dict(job, probe=f"{tag}/{i}", times=ts)

    rows, builds = compiled(nets, jobs)
    jsonl(out/"native.jsonl.gz", rows)
    write(out/"build.json", builds)
    return dict(templates=len(items), instances=len(nets), traces=len(rows))


def evaluate(table, width):
    labels = list(range(width))
    settings = []
    for start in range(0, 3*width, width):
        known = {k: v[start:start+width] for k, v in table.items()}
        p = identify(labels, known)
        replay(labels, known, p)
        settings.append(p)
    hidden = identify(labels*3, table)
    replay(labels*3, table, hidden)
    merged = {k: [set.union(*v[i::width]) for i in labels] for k, v in table.items()}
    drift = identify(labels, merged)
    replay(labels, merged, drift)
    if drift.get("rounds") and not hidden.get("rounds"):
        raise ValueError("Relaxed nuisance parameter improved coverage")
    if hidden.get("rounds") and not all(p.get("rounds") for p in settings):
        raise ValueError("Hidden settings improved coverage")
    return dict(known=settings, fixed=hidden, drifting=drift)


def stats(rs, channel):
    ps = [r[channel] for r in rs]
    solved = [p["fixed"] for p in ps if p["fixed"]["status"] == "planned"]
    return dict(templates=len(rs), known=sum(all(s["status"]=="planned" for s in p["known"]) for p in ps),
                fixed=len(solved), drifting=sum(p["drifting"]["status"]=="planned" for p in ps),
                adaptive_gain=sum(len(p["fixed"]) > p["rounds"] for p in solved),
                fixed_tests=sum(len(p["fixed"]) for p in solved), adaptive_tests=sum(p["rounds"] for p in solved),
                rounds=dict(Counter(str(p["rounds"]) for p in solved)))


def run(out):
    check_native(BASE/"capture")
    nets, items = tasks()
    records = read_rows(BASE/"capture/native.jsonl.gz")
    refs = {(r["key"], r["probe"]): r["paths"] for r in records}
    if len(records) != len(refs):
        raise ValueError("Repeated test id")
    results = []
    for item in items:
        width = len(nets[item["versions"][0]]["blocks"])
        downstream, full = {}, {}
        for name, job in item["choices"].items():
            downstream[name], full[name] = [], []
            for k in item["versions"]:
                paths = []
                for i, ts in enumerate(clocks(job["times"])):
                    p = refs.pop((k, f"{name}/{i}"))
                    if traces(nets[k], dict(job, times=ts)) != p:
                        raise ValueError("Runtime mismatch")
                    paths.append(p)
                downstream[name].extend(responses(paths, width))
                full[name].extend(responses(paths, width, sink=False))
        results.append(dict(batch=item["batch"], key=item["key"], width=width, tests=len(downstream),
                            sink=evaluate(downstream, width), all=evaluate(full, width)))
    if refs:
        raise ValueError("Extra native measurements")
    jsonl(out/"policies.jsonl.gz", results)
    jsonl(out/"failures.jsonl.gz", (r for r in results if r["sink"]["fixed"]["status"] == "unresolved"))
    return {b: {channel: stats(rs, channel) for channel in ("sink", "all")}
            for b, rs in grouped(results, lambda r: r["batch"]).items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
