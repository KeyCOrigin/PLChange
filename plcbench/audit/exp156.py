"""Permission stress, always historical. Forecast first; archive blinded-to-price inputs."""
from itertools import product
from random import Random
from collections import Counter
import sys

from ..core.data import ROOT,read
from ..networks.chains import signature
from ..verification.preview import preview
from ..verification.screen import route
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import BASE as PAST,banks,decide,allowed
from .exp155 import BASE as STATION,jobs

BASE=ROOT/"evidence/156-permissions"


def station_cases():
    check_native(STATION/"result")
    check_native(STATION/"capture")
    if read(STATION/"result/summary.json")["mismatches"]:
        raise ValueError("Divergent state machine")
    rows=read_rows(STATION/"capture/native.jsonl.gz")
    # The three channels are fault, processing, complete. A fourth bit is the OR of the Qs.
    for sensor,order in dict(q=(None,None,3),fault=(1,2,0),processing=(0,2,1),complete=(0,1,2)).items():
        mapping={ord(format(w,"x")):str(sum(((w>>j)&1)<<i for i,j in enumerate(order) if j is not None))
                 for w in range(16)}
        paths={}
        for r in rows:
            seq=paths.setdefault((r["version"],r["tag"]),[])
            if r["clock"]!=len(seq):
                raise ValueError("Clock order")
            seq.append([s.translate(mapping) for s in r["paths"]])
        for modes in (["source"],["source","plus"],["long"],["compressed"]):
            universe={j["probe"]:(j,[paths[v,j["probe"]] for v in modes]) for j in jobs()}
            for scope in ("all","short","loaded"):
                if scope!="all" and modes!=["source"]:
                    continue
                tags=[k for k in universe if scope=="all" or scope=="short" and int(k.split("-")[0])<=1000
                      or scope=="loaded" and k.endswith("-loaded")]
                yield dict(id=f"station.{'+'.join(modes)}.{sensor}.{scope}",group="station",
                           width=3,versions=len(modes),allowed=sorted(tags),all=universe)


def submenus():
    past=banks()
    check_native(PAST/"result")
    preds=read_rows(PAST/"result/predictions.jsonl.gz")
    rng=Random(156)
    seen=set()
    for r,p in zip(past,preds,strict=True):
        if r["group"]!="historical" or p["features"]["reason"]!="potential":
            continue
        for n,seed in product((1,2,3,4,8,16,24),range(5)):
            if n>=len(r["allowed"]):
                continue
            keys=sorted(rng.sample(r["allowed"],n))
            code=signature([r["id"],keys])
            if code not in seen:
                seen.add(code)
                yield dict(id=r["id"]+"."+code,group="subsets",width=r["width"],versions=r["versions"],
                           allowed=keys,all=allowed(r),parent=r["id"],draw=[n,seed])
    source,=[r for r in past if r["id"]=="gated.all"]
    menu=source["all"]
    for enable,valid,pulse,dt in product(("ready","vary"),("high","vary"),
                                         ("any","stable","transition","no_fall"),("all","nominal","low","near")):
        keys=[]
        for tag in sorted(menu):
            ms,e,v,p=tag.split("-")
            if e=="off" or v=="low" or enable=="ready" and e!="ready" or valid=="high" and v!="high":
                continue
            if (pulse=="stable" and p in ("fall","rise") or pulse=="transition" and p in ("none","held")
                    or pulse=="no_fall" and p=="fall"):
                continue
            if (dt=="nominal" and int(ms)!=334 or dt=="low" and int(ms)>334 or
                    dt=="near" and not 249<=int(ms)<=501):
                continue
            keys.append(tag)
        code=signature(keys)
        if code in seen or keys==source["allowed"]:
            continue
        seen.add(code)
        yield dict(id=".".join(("cap",enable,valid,pulse,dt)),group="cap",width=4,versions=1,
                   allowed=keys,all=menu)


def prepare(out):
    rows=list(station_cases())+list(submenus())
    if len(set(r["id"] for r in rows))!=len(rows):
        raise ValueError("Duplicate arm")
    # Store each large unfiltered bank once.
    pools={}
    for r in rows:
        k=signature(r["all"])
        if pools.setdefault(k,r["all"])!=r.pop("all"):
            raise ValueError("Pool collision")
        r["pool"]=k
    jsonl(out/"pools.jsonl.gz",(dict(id=k,bank=v) for k,v in sorted(pools.items())))
    jsonl(out/"tasks.jsonl.gz",rows)
    return dict(pools=len(pools),groups=dict(Counter(r["group"] for r in rows)))


def tasks():
    src=BASE/"bank"
    check_native(src)
    pools={r["id"]:r["bank"] for r in read_rows(src/"pools.jsonl.gz")}
    return [dict(r,all=pools[r["pool"]]) for r in read_rows(src/"tasks.jsonl.gz")]


def forecast(out):
    rows=[]
    free={}
    for r in tasks():
        bank=allowed(r)
        # Controls removing permissions must be costed on the original, legal test menu.
        row=decide(dict(r,all=bank))
        if r["pool"] not in free:
            free[r["pool"]]=preview(r["all"],r["width"])
        f=preview(bank,r["width"])
        row["controls"].update(optimism=row["features"],free=free[r["pool"]],
                               one=preview(bank,r["width"],limit=1))
        rows.append(dict(row,features=f,choice=route(f)))
    jsonl(out/"predictions.jsonl.gz",rows)
    return {k:dict(n=len(v),calls=sum(r["choice"]=="feedback" for r in v),
                   reasons=dict(Counter(r["features"]["reason"] for r in v)))
            for k,v in grouped(rows,lambda r:r["group"]).items()}


if __name__=="__main__":
    flag="--prepare" in sys.argv
    if flag:
        sys.argv.remove("--prepare")
    command(prepare if flag else forecast,__doc__)
