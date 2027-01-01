"""Recover the AOI source time and a wait-state path, including timeout feedback."""
import argparse
import sys

from ..core.data import ROOT, write
from ..networks.heartbeat import simulate, start_for
from ..networks.native import build_networks
from ..verification.campaign import responses
from ..verification.latent import identify, replay
from ..verification.retest import clocks
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp120 import tasks

BASE = ROOT/"evidence/123-reach"
MODES = ("free", "latch", "closed")
PTS = (20, 40, 60, 1000)
BLOB = "6e5d955656b3dc46909ba13f713fa77ebe15ebf4"


def setup():
    nets, items = tasks()
    item, = [x for x in items if x["key"].startswith("209126")]
    net = nets[item["versions"][0]]
    menu = {k:(j["times"][1], j["signals"]) for k,j in item["choices"].items()}
    menu.update({"334."+k[3:]:(334,x) for k,(p,x) in list(menu.items()) if p==20})
    return net, menu


def native(out):
    net, menu = setup()
    nets = {f"{mode}-{pt}":dict(net, blocks=[*net["blocks"][:2],["ton",pt,net["blocks"][2][2]]])
            for mode in MODES for pt in PTS}
    rows = []
    with build_networks(nets, heartbeat={k:k.split("-")[0] for k in nets}) as (execute, info):
        for k in nets:
            for tag,(p,words) in menu.items():
                if p==334 and not k.endswith("-1000"):
                    continue
                for i,ts in enumerate(clocks([p*t for t in range(16)])):
                    paths = [execute(k, words, ts, 8, mask) for mask in (0,1,2,4)]
                    rows.append(dict(key=k, test=tag, clock=i, paths=paths))
    jsonl(out/"native.jsonl.gz", rows)
    write(out/"build.json", info)
    return dict(rows=len(rows), programs=len(nets))


def run(out):
    check_native(BASE/"capture")
    _, menu = setup()
    raw = read_rows(BASE/"capture/native.jsonl.gz")
    refs = {(r["key"],r["test"],r["clock"]):r["paths"] for r in raw}
    if len(raw)!=len(refs):
        raise ValueError("Duplicate")
    bank, blocked, examples = {}, {}, []
    for pt in PTS:
        for tag,(p,words) in menu.items():
            if p==334 and pt!=1000:
                continue
            req = start_for(words)
            if req is None:
                blocked[pt,tag] = dict(pt=pt, test=tag, reason="nonzero_initial_run")
            for mode in MODES:
                paths = []
                for i,ts in enumerate(clocks([p*t for t in range(16)])):
                    r = refs.pop((f"{mode}-{pt}",tag,i))
                    check = [simulate(words,ts,pt,a,mode) for a in (None,0,1,2)]
                    if [v[0] for v in check]!=r:
                        raise ValueError("Independent execution mismatch")
                    if mode=="closed" and i==0:
                        examples.append(dict(pt=pt,test=tag,applied=[x[1] for x in check],paths=r))
                    if mode=="closed" and (pt,tag) not in blocked:
                        for a in (None,0,1,2):
                            _,applied = simulate(req,ts,pt,a,mode)
                            if applied != words:
                                blocked[pt,tag] = dict(pt=pt,test=tag,clock=i,stage=a,
                                    request=req,applied=applied,reason="wait_path")
                                break
                    paths.append(r)
                bank[pt,tag,mode] = responses(paths,3,False)
    if refs:
        raise ValueError("Leftover records")
    report, policies = {}, []
    for condition,pts in (("artificial", PTS[:3]), ("source",[1000]), ("source_long",[1000])):
        tags = [k for k,(p,_) in menu.items() if p!=334 or condition=="source_long"]
        labels = [0,1,2]*len(pts)
        for mode in (*MODES, "reuse"):
            table = {k:[x for pt in pts for x in bank[pt,k,"free" if mode=="reuse" else mode]]
                     for k in tags if mode!="reuse" or not any((pt,k) in blocked for pt in pts)}
            policy = identify(labels, table)
            checked = replay(labels, table, policy)
            policies.append(dict(domain=condition,mode=mode,policy=policy,replayed=checked))
            report[condition+"."+mode] = [len(table),len(policy["fixed"]) if "fixed" in policy else None,
                                           policy.get("rounds")]
    if report["artificial.free"] != [45,3,2]:
        raise ValueError("Baseline drift")
    jsonl(out/"policies.jsonl.gz",policies)
    jsonl(out/"unreachable.jsonl.gz",blocked.values())
    jsonl(out/"applied.jsonl.gz",examples)
    return dict(source=BLOB, results=report, traces=len(raw), conflicts=len(blocked))


if __name__ == "__main__":
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--native",action="store_true")
    args,sys.argv[1:]=p.parse_known_args()
    command(native if args.native else run,__doc__)
