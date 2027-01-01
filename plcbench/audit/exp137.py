"""Verify the four-stage feedback advantage against unconstrained fixed bit selection."""
from itertools import combinations,product
from functools import lru_cache

from ..core.data import ROOT
from ..networks.capfeed import BASE as PRIOR,jobs
from ..verification.acquire import minimum_bits,requirements
from ..verification.priced import masks
from .common import command,read_rows,jsonl
from .exp97 import check_native

BASE = ROOT/"evidence/137-certificate"
PAIRS = list(combinations(range(4),2))


def observations():
    check_native(PRIOR/"capture")
    wanted = {j["probe"]:j for j in jobs() if "-ready-high-" in j["probe"]}
    raw = {k:[set() for _ in range(4)] for k in wanted}
    count = {k:set() for k in wanted}
    for r in read_rows(PRIOR/"capture/native.jsonl.gz"):
        tag,clock = r["probe"].split("/")
        if r["key"]!="gated" or tag not in raw:
            continue
        count[tag].add(int(clock))
        for s,p in enumerate(r["paths"][1:]):
            row = "".join(str(int(v,16)>>b&1) for b in (3,0,1,2) for v in p[8:])
            raw[tag][s].add(row)
    if len(wanted)!=68 or any(c!=set(range(31)) for c in count.values()):
        raise ValueError("Incomplete native observations")
    return raw


def corrupt(row):
    yield row
    for i,b in enumerate(row):
        yield row[:i]+str(1-int(b))+row[i+1:]


def reports(k,raw):
    tag,bits = k.split(":")
    fields = list(range(8))+[8+i for i in range(24) if int(bits)>>i&1]
    return [{v for row in records for v in corrupt("".join(row[i] for i in fields))}
            for records in raw[tag]]


def billed(k):
    tag,mask = k.split(":")
    return 1000+15*int(tag.split("-")[0])+20*int(mask).bit_count()


def optimal_fixed(raw,free):
    choices = {}
    candidates = []
    cached = lru_cache(None)(minimum_bits)
    for tag,records in raw.items():
        as_bits = [{int(s[::-1],2) for s in rows} for rows in records]
        pairs = [{x^y for x,y in product(as_bits[i],as_bits[j])} for i,j in PAIRS]
        if free:
            options = set()
            for wanted in range(1,64):
                need = requirements([e for i,e in enumerate(pairs) if wanted>>i&1])
                m = cached(need)
                if m is not None:
                    options.add(m)
        else:
            options = set(masks(4))
        for mask in sorted(options):
            selected = (mask<<8)|255
            distances = [min((x&selected).bit_count() for x in xs) for xs in pairs]
            cover = sum(1<<i for i,d in enumerate(distances) if d>=3)
            k = f"{tag}:{mask}"
            candidates.append(dict(key=k,coverage=cover,distance=distances))
            choices[cover] = min(choices.get(cover,(10**9,"")),(billed(k),k))
    # Each fixed action separates some of six pairs, independent of earlier observations.
    opt = {0:(0,())}
    for covered,(value,k) in sorted(choices.items()):
        for prev,(cost,plan) in list(opt.items()):
            opt[prev|covered] = min(opt.get(prev|covered,(10**9,())),(cost+value,plan+(k,)))
    price,keys = opt[63]
    received = [reports(k,raw) for k in keys]
    if not all(any(o[i].isdisjoint(o[j]) for o in received) for i,j in PAIRS):
        raise ValueError("Unseparated fixed pair")
    return dict(price=price,tests=keys,states=len(opt)),candidates


def visit(node,possible,path,raw,examples,leaves):
    if "stage" in node:
        if possible!={node["stage"]}:
            raise ValueError("Incorrect label")
        leaves.append(dict(stage=node["stage"],path=path,price=sum(billed(h["test"]) for h in path)))
        return 0
    key = node["test"]
    outcomes = reports(key,raw)
    replies = {}
    for i in possible:
        for bits in outcomes[i]:
            replies.setdefault(bits,set()).add(i)
    routes = {}
    for bits,ids in sorted(replies.items()):
        mask = str(sum(1<<i for i in ids))
        routes.setdefault(mask,(ids,bits))
        if not path:
            examples.append(dict(bits=bits,stages=sorted(ids),next=node["branches"][mask].get("test")))
    if set(routes)!=set(node["branches"]):
        raise ValueError("Support drift")
    return len(replies)+sum(visit(node["branches"][m],ids,[*path,dict(test=key,bits=bits)],raw,
                                    examples,leaves) for m,(ids,bits) in routes.items())


def run(out):
    check_native(PRIOR/"result")
    prev, = [r for r in read_rows(PRIOR/"result/policies.jsonl.gz") if r["name"]=="gated.ready"]
    raw=observations()
    limited,a=optimal_fixed(raw,False)
    free,b=optimal_fixed(raw,True)
    old = prev["results"]["mixed"]["plans"]
    examples,leaves=[],[]
    p=old["feedback"]
    count=visit(p["tree"],set(range(4)),[],raw,examples,leaves)
    if max(x["price"] for x in leaves)!=p["price"] or limited["price"]!=old["fixed"]["price"]:
        raise ValueError("Different cost")
    jsonl(out/"limited.jsonl.gz",a)
    jsonl(out/"unrestricted.jsonl.gz",b)
    jsonl(out/"routes.jsonl.gz",examples)
    jsonl(out/"paths.jsonl",leaves)
    return dict(limited=limited,unrestricted=free,feedback=p["price"],
                feedback_advantage=free["price"]-p["price"],visited=count,
                first=len(examples),need_second=sum(r["next"] is not None for r in examples))


if __name__=="__main__":
    command(run,__doc__)
