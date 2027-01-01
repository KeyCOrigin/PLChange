"""Exact worst-case planning for persistent binary phase, noisy reads and active probes."""
from functools import lru_cache
from .verification.campaign import response_sets
from .verification.priced import price,STANDARD,reduce_actions


def prepare(table,costs):
    labels=[0,1,2]*2
    if not table or any(len(v)!=6 for v in table.values()) or table.keys()!=costs.keys():
        raise ValueError("expected six worlds")
    compact,prices,work=reduce_actions(labels,table,costs)
    return response_sets(compact,6),{k:price(v,STANDARD) for k,v in prices.items()},work


def plan(actions,prices,fee,errors):
    """Phase 0/1 each admits at most errors flipped phase reports across a diagnosis.
    Each probe can independently suffer the report errors already represented in its support.
    """
    if fee<0 or errors not in (0,1) or any(v<=0 for v in prices.values()):
        raise ValueError("invalid error or price bound")
    work=0

    @lru_cache(None)
    def visit(state,a,b):
        nonlocal work
        labels={i%3 for i in range(6) if state>>i&1}
        if len(labels)==1:
            return (0,0,0),dict(label=next(iter(labels)))
        best=None
        policy=None

        def offer(action,bill,groups):
            nonlocal best,policy,work
            work+=1
            if best and bill>best[0]:
                return
            result={}
            score=reads=steps=0
            for k,(worlds,ea,eb) in sorted(groups.items()):
                child,sub=visit(worlds,ea,eb)
                if child is None:
                    return
                result[str(k)]=sub
                score=max(score,child[0])
                reads=max(reads,child[1])
                steps=max(steps,child[2])
            candidate=(score+bill,reads+int(action=="phase"),steps+int(action!="phase"))
            if best is None or candidate<best:
                best,policy=candidate,dict(action=action,branches=result)

        if state&7 and state&56:
            left=state if b else state&7
            right=state if a else state&56
            offer("phase",fee,{0:(left,a,max(0,b-1)),1:(right,max(0,a-1),b)})
        for action,groups in actions.items():
            possible={state&g for g in groups if state&g}
            if state not in possible:
                offer(action,prices[action],{s:(s,a,b) for s in possible})
        return best,policy

    bound,tree=visit(63,errors,errors)
    return dict(status="planned" if bound else "unresolved",bound=bound,tree=tree,work=work,
                states=visit.cache_info().currsize)


def replay(table,costs,fee,errors,result):
    """Reconstruct each report using uncompressed supports and per-world disagreement counts."""
    visits=0
    def walk(node,worlds,reads,probes):
        nonlocal visits
        if "label" in node:
            if {k%3 for k in worlds}!={node["label"]}:
                raise ValueError("false diagnosis")
            return 0,reads,probes
        key=node["action"]
        branches={}
        if key=="phase":
            if reads>=errors*2+1:
                raise ValueError("redundant phase query")
            for report in (0,1):
                possible={w:e+int(report!=w//3) for w,e in worlds.items() if e+int(report!=w//3)<=errors}
                if possible:
                    branches[str(report)]=possible
            reads+=1
            cost=fee
        else:
            reports={}
            for w,e in worlds.items():
                for code in table[key][w]:
                    reports.setdefault(code,{})[w]=e
            for possible in reports.values():
                branches[str(sum(1<<i for i in possible))]=possible
            probes+=1
            cost=price(costs[key],STANDARD)
        if branches.keys()!=node["branches"].keys():
            raise ValueError("omitted report")
        visits+=len(branches)
        bills=[walk(node["branches"][k],v,reads,probes) for k,v in branches.items()]
        return cost+max(s[0] for s in bills),max(s[1] for s in bills),max(s[2] for s in bills)

    if not result["tree"]:
        # A perfect-phase observer is at least as informed as any bounded-error policy.
        for a,b in ((0,1),(0,2),(1,2),(3,4),(3,5),(4,5)):
            if all(v[a]&v[b] for v in table.values()):
                return dict(collision=[a,b],reports={k:min(v[a]&v[b]) for k,v in table.items()})
        raise ValueError("missing collision")
    bound=walk(result["tree"],{i:0 for i in range(6)},0,0)
    if tuple(result["bound"])!=bound:
        raise ValueError("incorrect worst case")
    return dict(branches=visits)
