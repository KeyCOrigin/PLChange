"""Run isolated 2/3-block projections from the frozen baseline and unseen public intake."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from ..audit.common import command, jsonl, read_rows
from ..audit.exp97 import check_native
from ..audit.exp111 import selection
from ..core.data import ROOT, sha, write
from ..verification.interval import tick
from .chains import extract_plus, instantiate, shape, signature
from .extract import extract
from .intake import fetch, git_id, select
from .native import build_networks
from .sim import probes, logic, difference

SEEN = ROOT/"evidence/112a-regression"
HOLDOUT = ROOT/"evidence/112b-holdout"


def analyze_file(source, row):
    path = source/row["blob"]
    result = dict(repo=row["repo"], link=row["link"], blob=row["blob"], matches=[], legacy=[])
    if not path.is_file():
        return dict(result, status="missing")
    raw = path.read_bytes()
    if git_id(raw) != row["blob"]:
        raise ValueError("Changed public object")
    ext = row["path"].split(".")[-1].lower()
    old, _ = extract(raw, ext)
    matches, log = extract_plus(raw, ext)
    return dict(result, status="covered" if matches else "unsupported", matches=matches,
                legacy=[r["key"] for r in old], stats=log, sha256=sha(raw))


def inventory(source, base, out):
    files = select() if base == SEEN else selection()
    rows = [analyze_file(source, s) for s in files]
    jsonl(out/"inventory.jsonl.gz", rows)
    return dict(files=len(files), counts=dict(Counter(r["status"] for r in rows)))


def expand(base):
    check_native(base/"extraction")
    rows = read_rows(base/"extraction/inventory.jsonl.gz")
    nets, templates = {}, {}
    for s, r in zip(select() if base == SEEN else selection(), rows, strict=True):
        if (s["repo"], s["blob"], s["link"]) != (r["repo"], r["blob"], r["link"]):
            raise ValueError("Corpus drift")
        for m in r["matches"]:
            net = m["net"]
            if signature(net) != m["key"] or shape(net) != m["topology"]:
                raise ValueError("Malformed projection")
            for k, value in instantiate(net):
                if nets.setdefault(k, value) != value:
                    raise ValueError("Instance collision")
            templates[m["key"]] = m
    return rows, templates, nets


def simulate(net, job, reset=None):
    blocks, cut = net["blocks"], job["cut"]
    state, q, result = [None]*len(blocks), [0]*len(blocks), []
    for i, (t, word) in enumerate(zip(job["times"], job["signals"], strict=True)):
        dt = 0 if i == 0 else t-job["times"][i-1]
        if i and dt <= 0:
            raise ValueError("Non-increasing timestamps")
        if i == cut and reset is not None:
            state[reset], q[reset] = None, 0
        for j, (kind, pt, expr) in enumerate(blocks):
            u = logic(expr, word, q)
            if kind in ("ton", "tof"):
                state[j], q[j] = tick(kind.upper(), pt, state[j], u, dt)
            elif kind in ("r_trig", "f_trig"):
                level = u if kind == "r_trig" else 1-u
                state[j], q[j] = level, int(level and not state[j])
            else:
                raise ValueError("Unknown stage")
        result.append(format(sum(x << j for j, x in enumerate(q)),"x"))
    return "".join(result)


def traces(net, job):
    return [simulate(net, job, i) for i in [None, *range(len(net["blocks"]))]]


def compiled(nets, jobs):
    rows, builds = [], []
    ordered = sorted(nets)
    for i in range(0, len(ordered), 48):
        batch = {k: nets[k] for k in ordered[i:i+48]}
        with build_networks(batch) as (execute, info):
            builds.append(dict(info, keys=list(batch)))
            for k, net in batch.items():
                masks = [0]+[1 << j for j in range(len(net["blocks"]))]
                for job in jobs(k, net):
                    paths = [execute(k, job["signals"], job["times"], job["cut"], m) for m in masks]
                    rows.append(dict(key=k, probe=job["probe"], paths=paths))
    return rows, builds


def native(base, out):
    _, _, nets = expand(base)
    rows, builds = compiled(nets, lambda k, net: probes(net))
    jsonl(out/"native.jsonl.gz", rows)
    write(out/"build.json", builds)
    return dict(instances=len(nets), tests=len(rows))


def verified(base, nets):
    check_native(base/"capture")
    native_rows = read_rows(base/"capture/native.jsonl.gz")
    table = {(r["key"], r["probe"]): r["paths"] for r in native_rows}
    if len(table) != len(native_rows):
        raise ValueError("Duplicate run")
    for k, net in sorted(nets.items()):
        width = len(net["blocks"])
        for job in probes(net):
            actual = table.pop((k, job["probe"]))
            predicted = traces(net, job)
            first = [difference(actual[0], p, job["cut"], 1 << (width-1)) for p in actual[1:]]
            yield dict(job, key=k, width=width, paths=actual, first=first, equal=actual==predicted,
                       mismatch=None if actual==predicted else predicted)
    if table:
        raise ValueError("Unmatched native run")


def size(rows, field):
    return dict(files=sum(bool(r[field]) for r in rows),
                repos=len({r["repo"].lower() for r in rows if r[field]}))


def score(base, out):
    files, templates, nets = expand(base)
    prior = expand(SEEN)[1] if base == HOLDOUT else {}
    shapes = {r["topology"] for r in prior.values()}
    cases = list(verified(base, nets))
    invalid = {r["key"] for r in cases if not r["equal"]}
    known = {r["key"] for r in cases} - invalid
    mapping = {k: [cid for cid, _ in instantiate(v["net"])] for k, v in templates.items()}
    valid = {k for k, keys in mapping.items() if set(keys) <= known}
    coverage = []
    for r in files:
        keys = [m["key"] for m in r["matches"] if m["key"] in valid]
        coverage.append(dict(repo=r["repo"], blob=r["blob"], status=r["status"], legacy=r["legacy"],
                             checked=keys, fixed=[k for k in keys if not templates[k]["symbolic"]],
                             symbolic=[k for k in keys if templates[k]["symbolic"]],
                             triple=[k for k in keys if templates[k]["width"]==3],
                             novel=[k for k in keys if k not in prior],
                             novel_shape=[k for k in keys if templates[k]["topology"] not in shapes]))
    jsonl(out/"coverage.jsonl.gz", coverage)
    jsonl(out/"results.jsonl.gz", cases)
    jsonl(out/"rejected.jsonl.gz", (r for r in coverage if not r["checked"]))
    jsonl(out/"failures.jsonl.gz", (r for r in cases if not r["equal"] or any(r["first"])))
    write(out/"instances.json", mapping)
    counts = {field: size(coverage, field) for field in
              ("repo", "legacy", "checked", "fixed", "symbolic", "triple", "novel", "novel_shape")}
    def repos(field):
        return {r["repo"].lower() for r in coverage if r[field]}
    return dict(counts=counts, lost=sorted(repos("legacy")-repos("checked")),
                gained=sorted(repos("checked")-repos("legacy")),
                conditional_only=len(repos("checked")-repos("fixed")), templates=len(templates),
                verified_templates=len(valid), new_templates=len(valid-set(prior)),
                new_topologies=len({templates[k]["topology"] for k in valid}-shapes),
                triple_templates=sum(templates[k]["width"]==3 for k in valid),
                instances=len(nets), trials=len(cases), mismatches=sum(not r["equal"] for r in cases),
                activated=sum(any(r["first"]) for r in cases if r["equal"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--holdout", action="store_true")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--cache", type=Path)
    mode.add_argument("--native", action="store_true")
    p.add_argument("--download", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    base = HOLDOUT if opts.holdout else SEEN
    if opts.download:
        if not opts.cache:
            raise ValueError("Specify cache for immutable source downloads")
        opts.cache.mkdir(parents=True, exist_ok=True)
        files = selection() if opts.holdout else select()
        with ThreadPoolExecutor(5) as pool:
            found = list(pool.map(lambda r: fetch(r, opts.cache), files))
        print("Available", sum(found), "of", len(files), flush=True)
    if opts.cache:
        command(lambda out: inventory(opts.cache, base, out), __doc__)
    else:
        command(lambda out: (native if opts.native else score)(base, out), __doc__)
