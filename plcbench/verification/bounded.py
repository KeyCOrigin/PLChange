"""Realize an observed two-test opportunity without enumerating the whole response catalogue."""
from .compact import conflict,cover
from .preview import preview
from .priced import add,price,STANDARD
from .screen import route
from .strategy import encode_options


def vector(bank,key):
    name,m=key.rsplit(":",1)
    return 1,int(m).bit_count(),bank[name][0]["times"][-1]


def build(bank,width,witness):
    key,states,second=witness
    work=0
    cache={}

    def leaf(state):
        labels={i%width for i in range(state.bit_length()) if state>>i&1}
        if len(labels)!=1:
            raise ValueError("Ambiguous preview leaf")
        return dict(stage=next(iter(labels)),rounds=0,price=0,path=(0,0,0))

    def split(action,worlds):
        nonlocal work
        if action not in cache:
            name,m=action.rsplit(":",1)
            replies={}
            for j,g in enumerate(bank[name][1]):
                for i,codes in enumerate(encode_options(g,width,int(m))):
                    work+=len(codes)
                    for code in codes:
                        replies[code]=replies.get(code,0)|(1<<(j*width+i))
            cache[action]=set(replies.values())
        work+=len(cache[action])
        return {str(v&worlds):leaf(v&worlds) for v in sorted(cache[action]) if v&worlds}

    def node(action,branches):
        last=max(branches.values(),key=lambda v:(v["price"],v["path"]))
        path=add(vector(bank,action),last["path"])
        return dict(test=action,branches=branches,path=path,price=price(path,STANDARD),
                    rounds=max(r["rounds"] for r in branches.values())+1)

    branches={}
    for state in states:
        work+=1
        if state in second:
            action=second[state]
            child=node(action,split(action,state))
        else:
            child=leaf(state)
        branches[str(state)]=child
    tree=node(key,branches)
    return dict(status="planned",rounds=tree["rounds"],path=tree["path"],price=tree["price"],
                tree=tree,work=work)


def recommend(bank,width,uses=1,fee=1,limit=8,*,certified=False):
    """Feasible bounded policy, no guarantee of global optimality beyond single-test certificates."""
    if type(limit)!=int or not 0<=limit<=8:
        raise ValueError("Preview budget out of range")
    memo={}
    f=preview(bank,width,details=memo,limit=limit,certified=certified)
    return realize(bank,width,uses,fee,f,memo)


def realize(bank,width,uses,fee,f,memo):
    chosen=route(f,uses,fee)
    if f["reason"]=="empty":
        p=dict(status="empty",work=0)
    elif f["reason"]=="single":
        p=dict(status="planned",work=0,path=f["vector"],rounds=1,price=f["value"],fixed=[f["key"]])
    elif f["reason"]=="blocked":
        p=conflict(bank,width,f["pair"])
    elif chosen=="feedback" and "witness" in memo:
        p=build(bank,width,memo["witness"])
        if p["price"]!=(f["fixed_floor"] if "fixed_floor" in f else f["upper"])-f["gap"]:
            raise ValueError("Estimate does not match feasible path")
    else:
        chosen="fixed"
        p=cover(bank,width,memo["pairs"],memo["best"])
    p["work"]+=f["work"]
    return dict(features=f,choice=chosen,plan=p)


def dispatch(bank,width,uses=1,fee=1,limit=8,*,triples=False):
    """Default live entry. Strict savings concern execution cost, not measured compute time."""
    return recommend(bank,width,uses,fee,limit,certified="triples" if triples else True)
