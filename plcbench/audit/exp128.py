"""Open all 256 subsets and check whether feedback only wins against a restricted sensor menu."""
from collections import defaultdict

from ..core.data import ROOT
from ..networks.study import traces
from ..verification.priced import compare, STANDARD, masks
from ..verification.retest import clocks
from ..verification.strategy import encode_options
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp125 import REG,BLIND,experiments

BASE = ROOT/"evidence/128-sensors"


def source(blind,keys):
    root = BLIND if blind else REG
    check_native(root/"capture")
    cases,nets,menus = experiments(blind)
    cases = {k:v for k,v in cases.items() if k in keys}
    needed = {key for r in cases.values() for key in r["versions"]}
    raw = {(r["key"],r["probe"]):r["paths"] for r in read_rows(root/"capture/native.jsonl.gz")
           if r["key"] in needed}
    for k,r in cases.items():
        bank = {}
        for tag in r["actions"]:
            j = menus[r["versions"][0]][tag]
            groups = []
            for name in r["versions"]:
                paths = []
                for i,ts in enumerate(clocks(j["times"])):
                    record = raw[name,f"{tag}/{i}"]
                    if traces(nets[name],dict(j,times=ts))!=record:
                        raise ValueError("Different native measurement")
                    paths.append(record)
                groups.append(paths)
            bank[tag] = j,groups
        yield k,r,bank


def views(bank,exact=False,clean=False):
    table,costs = {},{}
    for tag,(job,groups) in bank.items():
        for mask in range(256):
            key = f"{tag}:{mask}"
            words = []
            for paths in groups:
                if exact:
                    paths = paths[:1]
                if clean:
                    for stage in (0,1):
                        reports = set()
                        for path in paths:
                            bits = [int(x) >> 1 for x in path[1+stage][8:]]
                            bits += [int(v)&1 for i,v in enumerate(path[1+stage][8:]) if mask>>i&1]
                            reports.add(int("".join(map(str,bits)),2))
                        words.append(reports)
                else:
                    words.extend(encode_options(paths,2,mask))
            table[key] = words
            costs[key] = (1,mask.bit_count(),job["times"][-1])
    return table,costs


def run(out):
    cases,rows,failures = [],[],[]
    report = defaultdict(dict)
    for blind,root in ((False,REG),(True,BLIND)):
        check_native(root/"result")
        keys = {}
        for row in read_rows(root/"result/policies.jsonl.gz"):
            if row["kind"]!="source" or row["width"]!=2 or row["rejected"]:
                continue
            fixed,tree = (row["plans"]["mixed"][k] for k in ("fixed","feedback"))
            if "price" in fixed and fixed["price"]>tree["price"]:
                keys[row["id"]] = fixed["price"]-tree["price"]
        for k,r,bank in source(blind,keys):
            cases.append(r)
            table,costs = views(bank)
            def trial(tag,words,weights=STANDARD):
                allowed = {name:costs[name] for name in words}
                labels = [0,1]*(len(next(iter(words.values())))//2)
                result = compare(labels,words,allowed,weights)
                entry = dict(id=k,test=tag,weights=weights,results=result,actions=len(allowed))
                rows.append(entry)
                a,b = (result[s].get("price") for s in ("fixed","feedback"))
                if a is None or a<=b:
                    failures.append(entry)
                report[r["template"][:6]][tag] = [a,b]
                return a,b

            a,b = trial("limited",{t:v for t,v in table.items() if int(t.split(":")[1]) in masks(2)})
            if a-b!=keys[k]:
                raise ValueError("Restricted comparison drifted")
            trial("sink",{t:v for t,v in table.items() if t.endswith(":0")})
            trial("all",table)
            trial("bits_free",table,(1000,0,1))
            trial("time_free",table,(1000,20,0))
            trial("clean",views(bank,clean=True)[0])
            trial("exact_time",views(bank,exact=True)[0])
            trial("drift",{t:[set.union(*v[i::2]) for i in range(2)] for t,v in table.items()})
            for i in range(len(r["versions"])):
                trial(f"known_{i}",{t:v[2*i:2*i+2] for t,v in table.items()})
    if len(cases)<2:
        raise ValueError("Missing prior wins")
    jsonl(out/"policies.jsonl.gz",rows)
    jsonl(out/"templates.jsonl.gz",cases)
    jsonl(out/"lost_gain.jsonl.gz",failures)
    return dict(report)


if __name__=="__main__":
    command(run,__doc__)
