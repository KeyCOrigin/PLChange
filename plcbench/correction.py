"""Single-snapshot screening. No change metadata enters the static rules or model input."""
from difflib import SequenceMatcher
import re
from xml.etree import ElementTree as ET
from .networks.callgraph import cleaned

FIELDS=("01",)
SYSTEM="You review IEC 61131-3 Structured Text. Classify behavior, ignoring formatting and naming style. Answer with one digit."
WORD=r"[a-z_][\w.]*"
ASSIGN=re.compile(r"("+WORD+r")\s*:=\s*([^;]+);")
BOOL=re.compile(r"\b("+WORD+r")\s+(or|and|xor)\s+(not\s+)?\1\b")
PAIRS=(("min","max"),("high","low"),("up","down"),("open","close"),("positive","negative"),
       ("start","stop"),("left","right"),("enable","disable"),("on","off"))


def sections(raw):
    if len(raw)>1_000_000 or b"<!DOCTYPE" in raw.upper() or b"\0" in raw:
        raise ValueError("unsafe_xml")
    tree=ET.fromstring(raw)
    out={}
    for i,node in enumerate(tree.iter()):
        if node.tag.rsplit("}",1)[-1]!="ST" or not node.text:
            continue
        rows=[]
        for n,s in enumerate(cleaned(node.text).splitlines(),1):
            if s.strip():
                rows.append((n," ".join(s.split())))
        out[len(out)]=rows
    return out


def screen(rows):
    previous=None
    for n,s in rows:
        a=ASSIGN.fullmatch(s)
        if a:
            lhs,rhs=a[1],a[2].strip()
            if lhs==rhs or rhs=="not not "+lhs:
                yield n,"self_copy"
            if previous and previous[1]==lhs and not re.search(r"\b"+re.escape(lhs)+r"\b",rhs):
                yield n,"overwrite"
            if re.fullmatch(WORD,rhs):
                for x,y in PAIRS:
                    if any(lhs.endswith(f) and rhs.endswith(t) for f,t in ((x,y),(y,x))):
                        yield n,"opposed_names"
                        break
        if previous and previous[0]==s and re.match(WORD+r"\s*\(",s):
            yield n,"double_call"
        if BOOL.search(s) or re.search(r"\b("+WORD+r")\s*(?:<>|>=?|<=?|=)\s*\1\b",s):
            yield n,"redundant_test"
        if re.search(r"\b(?:if|elsif|while)\s+(?:true|false|0|1)\s+(?:then|do)\b",s):
            yield n,"constant_guard"
        if re.search(r"\b(?:and\s+false|or\s+true|in\s*:=\s*false\s*,\s*pt\s*:=|pt\s*:=\s*t#0ms\b)",s):
            yield n,"constant_control"
        previous=(s,a[1] if a else None)


def windows(a,b):
    """One symmetric, externally localized excerpt per version. No +/- markers or line numbers."""
    if a.keys()!=b.keys():
        raise ValueError("structural_change")
    changed=[]
    for k in a:
        left,right=([s for _,s in v[k]] for v in (a,b))
        for op,i,j,u,v in SequenceMatcher(None,left,right,autojunk=False).get_opcodes():
            if op!="equal":
                changed.append((k,i,j,u,v))
    if not changed:
        raise ValueError("unchanged_st")
    if len({r[0] for r in changed})!=1:
        raise ValueError("multiple_bodies")
    k=changed[0][0]
    out=[]
    for seq,start in ((a[k],1),(b[k],3)):
        i,j=changed[0][start],changed[-1][start+1]
        rows=seq[max(0,i-6):j+6]
        if not rows or j-i>25 or sum(len(s) for n,s in rows)>1800:
            raise ValueError("context_limit")
        out.append((rows,[n for n,s in seq[i:j]]))
    return k,out


def question(rows,reverse):
    label="0 = logic defect, 1 = plausible" if reverse else "0 = plausible, 1 = logic defect"
    return ("Does this PLC excerpt contain a likely functional bug? "+label+".\n"+
            "\n".join(s for n,s in rows)+"\nAnswer:")


def margin(logits):
    direct,reverse=logits
    return ((direct[1]-direct[0])+(reverse[0]-reverse[1]))/2
