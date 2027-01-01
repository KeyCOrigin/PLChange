"""Keep all first-pass failures. Audit sample paths and register a stricter independent supplement."""
from collections import Counter
import re
from ..core.data import ROOT,sha,write,read
from . import exp169,exp173,exp177,exp178,exp179
from .common import command,jsonl,read_rows
from .exp97 import check_native

BASE=ROOT/"evidence/182-scope"
SKIP=re.compile(r"(?i)(?:^|[/_. -])(?:test(?:s|ing|files)?|demo[s]?|examples?|samples?|fixture[s]?|"
                r"tutorials?|train(?:ing)?|homework|generated|benchmark|exercises?|mock[s]?)(?=[/_. -]|$)")


def seal():
    return {p:sha((ROOT/p).read_bytes()) for p in
            ["scripts/index_187.py","docs/exp182-supplement.md","plcbench/audit/exp182.py"]}


def verify():
    exp173.verify()
    if exp178.policy()!=read(exp177.BASE/"policy.json") or seal()!=read(BASE/"result/lock.json"):
        raise ValueError("Policy changed")


def audit(out):
    exp173.verify()
    check_native(exp179.BASE/"result")
    rows=[]
    for t,r in zip(exp169.tasks(exp178.BASE),read_rows(exp179.BASE/"result/cases.jsonl"),strict=True):
        assert r["id"]==t["id"]
        rows.append(dict(repo=t["repo"],file=t["file"],unit=t["unit"],id=t["id"],cohort=t["cohort"],
                         sample=bool(SKIP.search(t["repo"]+"/"+t["file"])),ports=t["inputs"],
                         initial=t["model"]["first"],fields=t["fields"],status=r["status"],
                         inactive=not r.get("event_mask")))
    jsonl(out/"cases.jsonl",rows)
    write(out/"lock.json",seal())
    return dict(n=len(rows),flagged=sum(r["sample"] for r in rows),
                by_port=Counter(("ports" if r["ports"] else "closed")+(".idle" if r["inactive"] else ".active")
                                for r in rows))


if __name__=="__main__":
    command(audit,__doc__)
