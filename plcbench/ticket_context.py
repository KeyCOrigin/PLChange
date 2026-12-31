"""Old-file method context for retrieval, plus separate reference-side scope warnings."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re
from xml.parsers import expat

from .issue_st import parse
from .ticket_repair import meta


@lru_cache(maxsize=256)
def intervals(raw):
    """Return actual TwinCAT container boundaries. Never interpret tags in CDATA."""
    if re.search(br"<!\s*(DOCTYPE|ENTITY)",raw,re.I):
        return ()
    stack, ranges = [], []
    parser=expat.ParserCreate()
    def start(name,attrs):
        if name in ("Method","Property","Action"):
            stack.append((parser.CurrentLineNumber,attrs.get("Name","")))
    def end(name):
        if name in ("Method","Property","Action"):
            line,label=stack.pop()
            if label:
                ranges.append((line,parser.CurrentLineNumber,label))
    parser.StartElementHandler=start
    parser.EndElementHandler=end
    try:
        parser.Parse(raw,True)
    except expat.ExpatError:
        return ()
    return tuple(ranges)


def owner(raw,line):
    return next((name for a,b,name in intervals(raw) if a<=line<=b),"")


def identifiers(note):
    return set(re.findall(r"(?<!\w)[A-Za-z_]\w*(?!\w)",note.lower()))


def order(project,old,options,note):
    """Only exchange the positions of structurally identical alternatives."""
    ids=identifiers(note)
    if not ids:
        return list(options)
    sites={(ix,s.line):s for ix,rows in enumerate(project.sites) for s in rows}
    groups=defaultdict(list)
    for i,a in enumerate(options):
        ix,n=a["file"],a["line"]
        s=sites[ix,n]
        groups[ix,s.key,parse(s.text),parse(a["value"])].append(i)
    result=list(options)
    for (ix,*_),positions in groups.items():
        if len(positions)<2:
            continue
        raw=old[project.files[ix]]
        indexed=[(i,owner(raw,options[i]["line"]).lower()) for i in positions]
        mentioned={label for i,label in indexed if label in ids}
        if len(mentioned)!=1:
            continue
        choices=sorted(indexed,key=lambda pair:pair[1] not in mentioned)
        for dst,(src,_) in zip(positions,choices,strict=True):
            result[dst]=options[src]
    return result


def depth(raw,line):
    prefix=raw.decode().splitlines()[:line-1]
    body="\n".join(prefix).rsplit("<ST><![CDATA[",1)[-1]
    body=re.sub(r"\(\*.*?\*\)|//[^\n]*","",body,flags=re.S)
    return len(re.findall(r"(?im)^\s*IF\b",body))-len(re.findall(r"(?im)^\s*END_IF\b",body))


def review(path,old,new,x,y):
    """Risk labels affect reporting only. They are never passed to the controller."""
    left,right=meta(x.text)[1],meta(y.text)[1]
    d0,d1=depth(old,x.line),depth(new,y.line)
    flags=[]
    if re.search("version|build",Path(path).stem,re.I) and re.search("build|version|revision",x.key,re.I):
        flags.append("metadata")
    if x.key in ("if","elsif","while") and left and right and left.keys().isdisjoint(right):
        flags.append("disjoint_conditions")
    if d0!=d1:
        flags.append("branch_depth")
    if owner(old,x.line).lower()!=owner(new,y.line).lower():
        flags.append("different_method")
    return dict(line=x.line,after_line=y.line,depth=[d0,d1],flags=flags,shared=len(left.keys()&right))
