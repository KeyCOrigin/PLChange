"""Construct bounded feedback witnesses from pairwise ambiguity, before enumerating noisy reports."""
from functools import lru_cache
from itertools import combinations

from .compact import cover
from .priced import STANDARD,add,masks,price
from .screen import pack
from .strategy import encode_options


def maximal(neighbors,n):
    """Enumerate maximal cliques as bit masks. Report supports are always subsets of these."""
    def visit(picked,available,excluded):
        if not available:
            if not excluded:
                yield picked
            return
        while available:
            bit=available&-available
            i=bit.bit_length()-1
            adjacent=neighbors[i]
            available^=bit
            yield from visit(picked|bit,available&adjacent,excluded&adjacent)
            excluded|=bit
    return tuple(sorted(visit(0,(1<<n)-1,0)))


def propose(bank,width,*,retain=True,limit=64,depth=4,uses=1,fee=1):
    """Conservative precheck. Same fault with a different phase can affect a later test."""
    if (not bank or type(limit)!=int or not 0<=limit<=256 or not 1<=depth<=5
            or width not in (2,3,4) or uses<1 or fee<0):
        raise ValueError("invalid panel")
    size=width*len(next(iter(bank.values()))[1])
    if not 2<=size<=9:
        raise ValueError("invalid world count")
    pairs=[(i,j) for i,j in combinations(range(size),2) if i%width!=j%width]
    joint=pairs+[(i,j) for i,j in combinations(range(size),2) if i%width==j%width]
    required=255<<(8*(width-1))
    vertices=(1<<size)-1
    goal=(1<<len(pairs))-1
    best={}
    graphs={}
    seen=set()
    work=0
    for key,(j,groups) in sorted(bank.items(),key=lambda item:(item[1][0]["times"][-1],item[0])):
        if (len(groups)*width!=size or len(j["times"])!=16 or j["cut"]!=8 or
                any(not g or any(len(v)!=width+1 for v in g) for g in groups)):
            raise ValueError("malformed path bank")
        worlds=tuple(frozenset(pack(v[i+1][8:],width) for v in g) for g in groups for i in range(width))
        work+=sum(len(g) for g in groups)*width+size
        if worlds in seen:
            continue
        seen.add(worlds)
        deltas=[{x^y for x in worlds[i] for y in worlds[l]} for i,l in (joint if retain else pairs)]
        work+=sum(len(worlds[i])*len(worlds[l]) for i,l in (joint if retain else pairs))
        for m in masks(width):
            sep=0
            for bit,values in enumerate(deltas):
                work+=len(values)
                if all((d&(required|m)).bit_count()>2 for d in values):
                    sep|=1<<bit
            cost=(1,m.bit_count(),j["times"][-1])
            item=price(cost,STANDARD),cost,f"{key}:{m}"
            coverage=sep&goal
            if coverage not in best or item<best[coverage]:
                best[coverage]=item
            if sep and (sep not in graphs or item<graphs[sep]):
                graphs[sep]=item

    baseline=cover(bank,width,pairs,best)
    work+=baseline["work"]
    visited=0
    clique_count=0

    def finish(mode,plan=baseline):
        return dict(mode=mode,states=visited,patterns=len(best),graphs=len(graphs),
                    cliques=clique_count,plan=dict(plan,work=work))

    if baseline["status"]!="planned":
        return finish("conflict")
    cap=baseline["price"]
    if not limit or size==2 or 2*min(v[0] for v in best.values())>=cap:
        return finish("single_or_disabled")
    actions=[]
    for sep,(bill,vec,key) in sorted(graphs.items(),key=lambda x:x[1]):
        if bill>=cap:
            break
        neighbors=[vertices^(1<<i) for i in range(size)]
        for ix,(a,b) in enumerate(joint):
            if sep>>ix&1:
                neighbors[a]^=1<<b
                neighbors[b]^=1<<a
        supports=maximal(neighbors,size)
        work+=len(joint)+size*len(supports)
        clique_count+=len(supports)
        actions.append((bill,vec,key,supports))

    @lru_cache(None)
    def choose(state,left):
        nonlocal work,visited
        labels={i%width for i in range(size) if state>>i&1}
        if len(labels)==1:
            return 0,None,{},next(iter(labels))
        if not left or visited>=limit:
            return None
        visited+=1
        winner=None
        threshold=cap
        for bill,vec,key,supports in actions:
            work+=1
            if bill>=threshold:
                break
            work+=len(supports)
            children={s&state for s in supports if s&state}
            if state in children:
                continue
            branches={}
            worst=0
            for s in sorted(children,key=lambda x:(-x.bit_count(),x)):
                child=choose(s,left-1)
                if child is None or child[0]+bill>=threshold:
                    break
                worst=max(worst,child[0])
                branches[s]=child
            else:
                threshold=bill+worst
                winner=threshold,key,branches,vec
        return winner

    tree=choose(vertices,depth)
    if tree is None:
        return finish("no_witness")
    replies={}

    def realize(node,state):
        nonlocal work
        _,key,branches,v=node
        labels={i%width for i in range(size) if state>>i&1}
        if len(labels)==1:
            return dict(stage=next(iter(labels)),price=0,path=(0,0,0),rounds=0)
        if not key:
            raise ValueError("ambiguous leaf")
        if key not in replies:
            tag,mask=key.rsplit(":",1)
            table={}
            for j,g in enumerate(bank[tag][1]):
                for i,codes in enumerate(encode_options(g,width,int(mask))):
                    work+=len(codes)
                    for x in codes:
                        table[x]=table.get(x,0)|1<<(j*width+i)
            replies[key]=set(table.values())
        actual=sorted({s&state for s in replies[key] if s&state})
        children={}
        for subset in actual:
            work+=len(branches)
            # Every real report is contained in some conservative child.
            match=min((s for s in branches if subset&s==subset),key=lambda s:(branches[s][0],s))
            children[str(subset)]=realize(branches[match],subset)
        high=max(children.values(),key=lambda t:(t["price"],t["path"]))
        path=add(v,high["path"])
        return dict(test=key,branches=children,path=path,price=price(path,STANDARD),
                    rounds=1+max(t["rounds"] for t in children.values()))

    root=realize(tree,vertices)
    if root["price"]>tree[0] or root["price"]>=cap:
        raise ValueError("invalid conservative bound")
    if 1000*uses*(cap-root["price"])<=fee*work:
        return finish("overhead")
    return finish("feedback",dict(status="planned",tree=root,price=root["price"],rounds=root["rounds"],
                                  path=root["path"]))
