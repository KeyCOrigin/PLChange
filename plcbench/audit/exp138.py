"""Replay returned commands, labels, cost boundaries and contradictory reports."""
from collections import Counter
from ..core.data import ROOT
from ..verification.dispatch import dispatch,records,observations
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp137 import BASE as PROOF,reports,observations as native_words

BASE=ROOT/"evidence/138-dispatch"


def run(out):
    check_native(PROOF)
    raw=native_words()
    checked,paths = 0,[]
    first=dispatch()
    for r in read_rows(PROOF/"routes.jsonl.gz"):
        h=[dict(test=first["action"]["test"],bits=r["bits"])]
        decision = dispatch(h)
        if decision["stages"]!=r["stages"] or decision["action"]["test"]!=r["next"]:
            raise ValueError("Unexpected transition")
        opts=reports(r["next"],raw)
        for s in r["stages"]:
            for reply in sorted(opts[s]):
                history = [*h,dict(test=r["next"],bits=reply)]
                last = dispatch(history)
                if last.get("stage")!=s or last["spent"]>first["worst_price"]:
                    raise ValueError("Invalid resolution")
                checked+=1
        paths.append(dict(input=h,next=decision))
    jsonl(out/"paths.jsonl.gz",paths)
    rows,failures=[],[]
    for batch in ("previous","third","fourth","source"):
        for k in records(batch):
            for mode in ("auto","feedback","fixed"):
                answer = dispatch(batch=batch,key=k,algorithm=mode)
                if answer["status"]=="unresolved":
                    failures.append(dict(key=k,batch=batch,**answer))
                    continue
                tag = answer["action"]["test"]
                options,_ = observations(batch,k,tag)
                for j in range(len(options)):
                    history = []
                    result = answer
                    while result["status"]=="request":
                        action=result["action"]
                        opts,_=observations(batch,k,action["test"])
                        word=max(sorted(opts[j]),key=lambda v:sum(v in opts[w] for w in result["worlds"]))
                        history.append(dict(test=action["test"],bits=format(word,
                                                   f"0{len(action['reads'])}b")))
                        if len(history)>answer["worst_trials"]:
                            raise ValueError("Trial budget exceeded")
                        result=dispatch(history,batch=batch,key=k,algorithm=mode)
                    if (result["status"]!="identified" or j not in result["worlds"] or
                            result["spent"]>answer["worst_price"]):
                        raise ValueError("Incorrect label or charge")
                    rows.append(dict(key=k,batch=batch,mode=mode,world=j,history=history,
                                     price=result["spent"],stage=result["stage"]))
    jsonl(out/"campaigns.jsonl.gz",rows)
    jsonl(out/"unresolved.jsonl.gz",failures)
    contradictory = dispatch([dict(test=first["action"]["test"],bits="10101010")])
    if contradictory["status"]!="inconsistent":
        raise ValueError("Contradiction accepted")
    jsonl(out/"contradiction.jsonl",[contradictory])
    return dict(exhaustive=checked,sampled=len(rows),unresolved=len(failures),
                choices=dict(Counter(dispatch(uses=n,fee=f)["planner"]
                                     for n in (1,10,100) for f in (0,1,100,1000))))


if __name__=="__main__":
    command(run,__doc__)
