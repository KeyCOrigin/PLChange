"""Register small PLC correction candidates using only history labels, paths and object IDs."""
from collections import Counter
import re
from ..core.data import ROOT
from .common import command,jsonl,read_rows

BASE=ROOT/"evidence/240-history"
SKIP=re.compile(r"(?i)test|[\\/]demo|example|sample[\\/]|_libraries|generated|mock|benchmark|tutorial")
INTENT=re.compile(r"(?i)\b(?:fix(?:ed|es|ing)?|bug\w*|hotfix|wrong|correct(?:ed|s)?|incorrect\w*|stuck|"
                  r"never|prevent(?:ed|s)?|missing|instead|off.by.one|regression|fails?|avoid|faulty|broken)\b")
BEHAVIOR=re.compile(r"(?i)trigger|timer|timeout|delay|latch|copy|paste|operand|condition|edge|inver|variable|"
                    r"duplicat|logic|wrong|operator|reset|interlock|negat|stuck|sign\b|limit|instead|assign|"
                    r"polarity|state|pulse|start|stop|counter|compar|initiali[sz]|duration|cycle|fault")
NOISE=re.compile(r"(?i)comment|spelling|readme|formatting|whitespace|warning|documentation|metadata|migration|"
                 r"typo|renam|copyright|spelling|line ending|build fix|version bump")


def reason(r):
    if not r["intent"] or not r["behavior"] or r["noise"]:
        return "message"
    if len(r["files"])!=1:
        return "scope"
    f,=r["files"]
    if not 1<=f["plus"]<=14 or not 1<=f["minus"]<=14:
        return "size"
    return "candidate"


def run(out):
    rows=read_rows(BASE/"history.jsonl.gz")
    reasons=[]
    kept=[]
    for r in rows:
        why=reason(r)
        reasons.append(dict(repo=r["repo"],commit=r["commit"],reason=why))
        if why=="candidate":
            kept.append(dict(repo=r["repo"],commit=r["commit"],parent=r["parent"],**r["files"][0]))
    jsonl(out/"excluded.jsonl.gz",(r for r in reasons if r["reason"]!="candidate"))
    jsonl(out/"candidates.jsonl",kept)
    return dict(history=len(rows),repos=len(read_rows(BASE/"heads.jsonl")),reasons=Counter(t["reason"] for t in reasons),
                eligible_repos=len({r["repo"] for r in kept}),eligible_owners=len({r["repo"].split("/")[0] for r in kept}))


if __name__=="__main__":
    command(run,__doc__)
