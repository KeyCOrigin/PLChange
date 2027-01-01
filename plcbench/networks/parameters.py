"""Replay formerly rejected symbolic timer presets under explicit, shared assignments."""
import argparse
from itertools import product
from pathlib import Path
import re
import sys

from ..audit.common import command, grouped, jsonl, read_rows
from ..audit.exp97 import check_native
from ..audit.exp100 import execute, stats
from ..core.data import ROOT, dump, sha, write
from ..native.networks import networks, capture
from .extract import IDENT, params, extract
from .intake import git_id, select
from .sim import probes

BASE = ROOT / "evidence/101-parameters"
GRID = (19, 20, 21, 140, 141)


def symbolic(text, kind):
    m = re.search(r"(?:^|,)\s*pt\s*:=\s*(" + IDENT + r")\s*(?=,|$)", text)
    if not m:
        return params(text, kind)
    # Still check all other arguments, duplicate pins and block type.
    rec = params(text[:m.start(1)] + "t#1ms" + text[m.end(1):], kind)
    rec["pt"] = m[1]
    return rec


def template(net):
    names = {}
    blocks = []
    for kind, pt, expr in net["blocks"]:
        if isinstance(pt, str):
            pt = names.setdefault(pt, f"p{len(names)}")
        blocks.append([kind, pt, expr])
    return dict(ports=net["ports"], blocks=blocks)


def key(net):
    return sha(dump(net).encode())[:20]


def recover(cache, out):
    rows = []
    for r, s in zip(networks()[0], select(), strict=True):
        if r["matches"]:
            continue
        raw = (cache / s["blob"]).read_bytes()
        if git_id(raw) != s["blob"]:
            raise ValueError("Source changed")
        pairs, log = extract(raw, s["path"].lower().split(".")[-1], symbolic)
        kept = []
        for pair in pairs:
            net = template(pair["net"])
            if any(isinstance(b[1], str) for b in net["blocks"]):
                kept.append(dict(pair, net=net, key=key(net)))
        rows.append(dict(blob=r["blob"], repo=s["repo"], stats=log, matches=kept))
    jsonl(out / "inventory.jsonl.gz", rows)
    supported = [r for r in rows if r["matches"]]
    return dict(replayed=len(rows), conditional_files=len(supported),
                conditional_repos=len({r["repo"] for r in supported}),
                templates=len({m["key"] for r in rows for m in r["matches"]}))


def assignments(net):
    names = sorted({pt for _, pt, _ in net["blocks"] if isinstance(pt, str)})
    for values in product(GRID, repeat=len(names)):
        setting = dict(zip(names, values))
        concrete = [[kind, setting.get(pt, pt), expr] for kind, pt, expr in net["blocks"]]
        yield setting, dict(net, blocks=concrete)


def expand():
    check_native(BASE / "extraction")
    rows = read_rows(BASE / "extraction/inventory.jsonl.gz")
    templates = {m["key"]: m["net"] for r in rows for m in r["matches"]}
    nets, instances = {}, []
    for k, net in sorted(templates.items()):
        if key(net) != k:
            raise ValueError("Template changed")
        for setting, case in assignments(net):
            cid = key(case)
            if nets.setdefault(cid, case) != case:
                raise ValueError("Key collision")
            instances.append(dict(template=k, setting=setting, key=cid))
    return nets, instances


def fixed(net):
    # Probe index 0 always uses the same 20ms period, irrespective of PT.
    return (p for p in probes(net) if p["probe"].startswith("0-"))


def native(out):
    nets, _ = expand()
    rows, builds, failed = capture(nets, fixed)
    jsonl(out / "runs.jsonl.gz", rows)
    write(out / "build.json", builds)
    return dict(structures=len(nets), failed=failed, probes=len(rows))


def run(out):
    nets, instances = expand()
    rows = list(execute(nets, BASE / "capture", fixed))
    if not all(r["equal"] for r in rows):
        raise ValueError("Inconsistent runtimes")
    lookup = grouped(rows, lambda r: r["key"])
    cases = []
    for instance in instances:
        for row in lookup[instance["key"]]:
            for i, first in enumerate(row["first"], 1):
                cases.append(dict(instance, probe=row["probe"], reset=i, first=first))
    groups = grouped(cases, lambda r: (r["template"], r["probe"], r["reset"]))
    findings = []
    for (k, probe, mask), rs in groups.items():
        baseline, = [r for r in rs if set(r["setting"].values()) == {20}]
        hit = next((r for r in rs if r["first"]), None)
        quiet = next((r for r in rs if not r["first"]), None)
        findings.append(dict(template=k, probe=probe, reset=mask, default=baseline,
                             hit=hit, quiet=quiet, mixed=bool(hit and quiet),
                             missed=bool(hit and not baseline["first"])))
    jsonl(out / "runs.jsonl.gz", rows)
    jsonl(out / "settings.jsonl.gz", instances)
    jsonl(out / "comparisons.jsonl.gz", findings)
    jsonl(out / "flips.jsonl.gz", (r for r in findings if r["mixed"]))
    return dict(concrete=len(nets), assignments=len(instances), counts=stats(rows),
                groups=len(findings), mixed=sum(r["mixed"] for r in findings),
                missed=sum(r["missed"] for r in findings),
                possible=sum(bool(r["hit"]) for r in findings),
                affected_templates=len({r["template"] for r in findings if r["mixed"]}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    action = p.add_mutually_exclusive_group()
    action.add_argument("--cache", type=Path)
    action.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command((lambda out: recover(opts.cache, out)) if opts.cache else native if opts.native else run, __doc__)
