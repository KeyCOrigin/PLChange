"""Weighted exact fixed schedules and feedback trees over a finite operation catalogue."""
from functools import lru_cache
from itertools import combinations

from .campaign import response_sets
from .latent import replay
from .strategy import encode_options

STANDARD = (1000, 20, 1)
COUNT = (1, 0, 0)


def masks(width):
    views = {0, (1 << (8*(width-1)))-1}
    for j in range(width-1):
        views.update(v << (8*j) for v in (1,2,7,224,255))
    return sorted(views)


def catalogue(bank, width, view="mixed"):
    """Paths in each entry are grouped by the same unknown preset for all runs."""
    if view not in ("sink","full","mixed") or width not in (2,3,4):
        raise ValueError("Invalid sensor family")
    fields = masks(width)
    if view!="mixed":
        fields = [fields[0 if view=="sink" else -1]]
    table, costs = {}, {}
    for name,(job,groups) in bank.items():
        for mask in fields:
            key = f"{name}:{mask}"
            table[key] = [words for paths in groups for words in encode_options(paths,width,mask)]
            costs[key] = (1,mask.bit_count(),job["times"][-1])
    return table,costs


def price(vector, weights):
    return sum(x*y for x,y in zip(vector,weights,strict=True))


def add(v,w):
    return tuple(a+b for a,b in zip(v,w,strict=True))


def total(row, uses=1, per_thousand=1):
    """Milli-points for all uses together. Solver is paid only once."""
    if type(uses)!=int or uses<1 or per_thousand<0:
        raise ValueError("Invalid usage or rate")
    return 1000*uses*row["price"] + per_thousand*row["work"]


def plan(labels, table, costs, adaptive, weights=STANDARD):
    n = len(labels)
    if (not 2<=n<=9 or set(table)!=set(costs) or len(weights)!=3 or min(weights)<0
            or weights[0]<=0 or len(set(labels))<2
            or any(len(v)!=3 or v[0]!=1 or min(v)<0 for v in costs.values())):
        raise ValueError("Invalid priced table")
    groups = response_sets(table,n)
    work = sum(len(r) for rows in table.values() for r in rows)
    pairs = [(i,j) for i,j in combinations(range(n),2) if labels[i]!=labels[j]]
    pair_bits = [(1<<a)|(1<<b) for a,b in pairs]
    values = {k:price(row,weights) for k,row in costs.items()}
    by_pair = []
    for i,bits in enumerate(pair_bits):
        sep = []
        for k,rs in groups.items():
            work += 1
            if not any(r&bits == bits for r in rs):
                sep.append(k)
        if not sep:
            a,b = pairs[i]
            return dict(status="unresolved",work=work,pair=[a,b],
                        common={k:min(r[a]&r[b]) for k,r in table.items()})
        by_pair.append(sep)

    if not adaptive:
        covered = dict.fromkeys(table,0)
        for i,options in enumerate(by_pair):
            for k in options:
                covered[k] |= 1 << i
        order = sorted(range(len(pairs)),key=lambda i:len(by_pair[i]))

        @lru_cache(None)
        def fixed(todo):
            nonlocal work
            if not todo:
                return (0,(0,0,0),())
            i = next(i for i in order if todo & (1<<i))
            best = None
            for k in by_pair[i]:
                work += 1
                v,c,keys = fixed(todo & ~covered[k])
                option = (v+values[k],add(c,costs[k]),(k,*keys))
                if best is None or option<best:
                    best = option
            return best

        val,vec,keys = fixed((1<<len(pairs))-1)
        return dict(status="planned",price=val,path=vec,work=work,states=fixed.cache_info().currsize,
                    rounds=vec[0],fixed=list(keys))

    @lru_cache(None)
    def choose(state):
        nonlocal work
        left = {labels[j] for j in range(n) if state>>j&1}
        if len(left)==1:
            return dict(stage=next(iter(left)),price=0,path=(0,0,0),rounds=0)
        best = None
        for k,possible in groups.items():
            work += 1+len(possible)
            subsets = sorted({state&r for r in possible if r&state})
            if state in subsets:
                continue
            children = {str(s):choose(s) for s in subsets}
            worst = max(children.values(),key=lambda t:(t["price"],t["path"]))
            val = values[k]+worst["price"]
            vec = add(costs[k],worst["path"])
            rounds = 1+max(t["rounds"] for t in children.values())
            if best is None or (val,rounds,vec,k)<(best["price"],best["rounds"],best["path"],best["test"]):
                best = dict(price=val,path=vec,rounds=rounds,test=k,branches=children)
        if best is None:
            raise ValueError("Pair analysis contradicted feedback")
        return best

    tree = choose((1<<n)-1)
    return dict(status="planned",price=tree["price"],path=tree["path"],rounds=tree["rounds"],
                states=choose.cache_info().currsize,tree=tree,work=work)


def audit(labels,table,costs,result,weights=STANDARD):
    if result["status"]=="unresolved":
        return replay(labels,table,result)
    if "fixed" in result:
        keys = result["fixed"]
        vec = tuple(sum(costs[k][i] for k in keys) for i in range(3))
        if any(labels[a]!=labels[b] and all(table[k][a]&table[k][b] for k in keys)
               for a,b in combinations(range(len(labels)),2)):
            raise ValueError("Unseparated pair")
        if (vec!=tuple(result["path"]) or price(vec,weights)!=result["price"]
                or len(keys)!=result["rounds"]):
            raise ValueError("Fixed bill changed")
        return len(keys)

    def visit(node, worlds, payment):
        if "stage" in node:
            if {labels[j] for j in worlds}!={node["stage"]}:
                raise ValueError("Wrong diagnosis")
            return [payment],0
        test = node["test"]
        by_code = {}
        for j in worlds:
            for code in table[test][j]:
                by_code.setdefault(code,set()).add(j)
        branches = {str(sum(1<<j for j in ids)):ids for ids in by_code.values()}
        if set(branches)!=set(node["branches"]):
            raise ValueError("Policy omits a report")
        bills, count = [],len(by_code)
        for key,ids in branches.items():
            leaves,seen = visit(node["branches"][key],ids,add(payment,costs[test]))
            bills.extend(leaves)
            count += seen
        return bills,count

    bills,checked = visit(result["tree"],range(len(labels)),(0,0,0))
    vec = max(bills,key=lambda v:(price(v,weights),v))
    if (price(vec,weights)!=result["price"] or vec!=tuple(result["path"])
            or max(x[0] for x in bills)!=result["rounds"]):
        raise ValueError("Worst path bill changed")
    return checked


def compare(labels, table, costs, weights=STANDARD):
    result = {}
    for name in ("fixed","feedback"):
        p = plan(labels,table,costs,name=="feedback",weights)
        p["checked"] = audit(labels,table,costs,p,weights)
        result[name] = p
    if result["fixed"]["status"]=="planned" and result["fixed"]["price"]<result["feedback"]["price"]:
        raise ValueError("Fixed schedule dominated all trees")
    return result


def reduce_actions(labels,table,costs,weights=STANDARD):
    """Equality of outcome subsets is sufficient. Do not merge worlds with the same label."""
    groups = response_sets(table,len(labels))
    work = sum(len(r) for rows in table.values() for r in rows)
    best = {}
    for k,rows in groups.items():
        signature = tuple(rows)
        work += 1+len(rows)
        candidate = price(costs[k],weights),costs[k],k
        if signature not in best or candidate<best[signature]:
            best[signature] = candidate
    names = sorted(t[2] for t in best.values())
    return {k:table[k] for k in names},{k:costs[k] for k in names},work
