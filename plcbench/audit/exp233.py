"""Retrospective natural negative control. A diagnosis now has to exclude a healthy execution."""
from ..core.data import ROOT
from ..chooser import choose
from ..verification.routing import solve,verify
from . import exp215,exp224
from .common import command,jsonl,grouped,read_rows
from .exp97 import check_native


def add_control(bank):
    """Keep existing two sensors. Bit one is padding, top bit is the original endpoint."""
    def triple(row):
        def pad(s):
            return "".join("0145"[int(x,16)] for x in s)
        return [pad(x) for x in row+[row[0]]]
    return {k:[job,[[triple(r) for r in group] for group in sets]] for k,(job,sets) in bank.items()}


def run(out):
    rows=[]
    proofs=[]
    for source in (exp215.BASE,exp224.BASE):
        check_native(source/"bank")
        for r in read_rows(source/"bank/banks.jsonl.gz"):
            if r["width"]!=2:
                continue
            for healthy in (False,True):
                bank=add_control(r["all"]) if healthy else r["all"]
                width=2+int(healthy)
                ref=solve(bank,width,["fixed","feedback"])
                verify(bank,width,ref)
                t,p=choose(bank,width)
                assert t.get("price")==ref["feedback"].get("price")
                assert t["status"]==ref["feedback"]["status"]
                info=dict(id=r["id"],unit=r["unit"],case=r["case"],view=r["view"],healthy=healthy,batch=source.name)
                proofs.append(dict(info,proof=p))
                rows.append(dict(info,decision=t,cheaper=t.get("price")!=ref["fixed"].get("price")))
    jsonl(out/"proofs.jsonl.gz",proofs)
    jsonl(out/"views.jsonl",rows)
    cases=[]
    for (batch,case),pairs in grouped(rows,lambda s:(s["batch"],s["case"])).items():
        def best(healthy):
            v=[s["decision"] for s in pairs if s["healthy"]==healthy and s["decision"]["status"]=="planned"]
            return min((r["rounds"] for r in v),default=0)
        if best(False)==0 and best(True):
            raise ValueError("negative control made impossible problem solvable")
        cases.append(dict(case=case,batch=batch,unit=pairs[0]["unit"],binary=best(False),three=best(True),
                          adaptive=any(s["cheaper"] for s in pairs)))
    jsonl(out/"cases.jsonl",cases)
    jsonl(out/"lost.jsonl",(s for s in cases if s["binary"] and not s["three"]))
    return {k:dict(cases=len(v),binary=sum(bool(s["binary"]) for s in v),three=sum(bool(s["three"]) for s in v),
                   adaptive=sum(s["adaptive"] for s in v),multi=sum(s["three"]>1 for s in v))
            for k,v in grouped(cases,lambda r:r["batch"]).items()}


if __name__=="__main__":
    command(run,__doc__)
