"""Resolve the original depth-limit scoring error by checking each caller, retaining Exp141."""
from .common import command,jsonl,read_rows
from .exp141 import BASE,nested


def run(out):
    rows=read_rows(BASE/"result/layers.jsonl.gz")
    before=read_rows(BASE/"result/failures.jsonl.gz")
    corrections=[]
    bad=[]
    for r in rows:
        variant,d,n=r["mode"].split("/")
        if nested(int(d),int(n),variant)!=r:
            raise ValueError("Fixture drift")
        if d=="12":
            expected=[None]*int(n)
            if r["statuses"]!=["depth_limit"]*int(n):
                raise ValueError("Lost caller or absent depth refusal")
            if r["expected"]!=expected:
                corrections.append(dict(mode=r["mode"],expected=expected,original=r["expected"]))
        else:
            expected=r["expected"]
        if r["observed"]!=expected:
            bad.append(r)
    if [r["mode"] for r in corrections]!=[r["mode"] for r in before]:
        raise ValueError("Changed error set")
    jsonl(out/"corrections.jsonl",corrections)
    jsonl(out/"failures.jsonl",bad)
    return dict(original_mismatches=len(before),scoring_errors=len(corrections),remaining=len(bad))


if __name__=="__main__":
    command(run,__doc__)
