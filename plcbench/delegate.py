"""A closed local repair loop. Only the judge can read post-change behavior."""
from dataclasses import dataclass
from pathlib import Path
import random
import re
from tempfile import TemporaryDirectory

from .history import (catalog, inputs, mutate, outputs, parse_atom, reread, snapshot)
from .workspace import sha

METHODS = ("order","rule","reader","route","agent")
STOP = set("the a this fix fixed fixes bug update updated change changed changes add added "
           "to of in is and now for with on at from not one has when it make new as "
           "was be up by some more clean work continued field code does should".split())


def words(text):
    parts = re.findall("[a-z]+|[0-9]+",re.sub(r"([a-z])([A-Z])",r"\1 \2",text).lower())
    return {w.removesuffix("s") for w in parts if len(w)>=3 and w not in STOP}


def duration(note):
    values = []
    for n,unit in re.findall(r"(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|seconds?|mins?|minutes?)\b",note.lower()):
        values.append(round(float(n)*(1 if unit.startswith(("ms","mill")) else 1000 if unit[0]=="s" else 60000)))
    return values


def score(note,site,value):
    text = note.lower()
    symbols = words(site["prefix"]+" "+site["old"])
    common = words(note)&symbols
    points = 3*len(common)
    kind,old = site["kind"],site["old"]
    if kind=="time":
        target = parse_atom(value,kind)
        nums = duration(note)
        if nums and target==nums[-1]:
            points+=12
        delta = target-parse_atom(old,kind)
        if delta>0 and re.search("increas|longer|extend|slower",text):
            points+=2
        if delta<0 and re.search("decreas|shorter|faster|reduc",text):
            points+=2
    elif kind=="compare":
        _,op,n = parse_atom(value,kind)
        _,prev,m = parse_atom(old,kind)
        if n!=m and re.search(r"(?<!\w)"+re.escape(n)+r"(?!\w)",text):
            points+=4
        if n==m or op==prev:
            points+=1
        if (op in (">=","<=") and re.search("equal|inclu|boundary|off.by.one",text)):
            points+=3
    elif kind=="bool":
        if value.upper()=="TRUE" and re.search(r"\b(enable|true|activate|allow)\b",text):
            points+=2
        if value.upper()=="FALSE" and re.search(r"\b(disable|false|prevent|remove)\b",text):
            points+=2
        if "NOT " in value.upper() and re.search("inver|opposite|negat|active.low",text):
            points+=2
    return points


@dataclass(frozen=True)
class Problem:
    note: str
    sites: list
    actions: tuple
    base: tuple
    tables: tuple
    scores: tuple
    route: str


def problem(sites,note,order=0):
    """Build every available action and input from the old version only."""
    actions = catalog(sites)
    if order==-1:
        actions.reverse()
    elif order:
        random.Random(order).shuffle(actions)
    base = snapshot(sites)
    tables,scores = [],[]
    for i,value in actions:
        site = sites[i]
        table = outputs(site["old"],site["kind"],value)
        tables.append(base[:i]+(table,)+base[i+1:])
        scores.append(score(note,site,value))
    ranked = sorted(scores,reverse=True)
    if len(actions)==1:
        route = "forced"
    elif ranked[0]>=3 and ranked[0]-ranked[1]>=2:
        route = "clear"
    elif len(words(note))<2 and not duration(note):
        route = "sparse"
    else:
        route = "delegate"
    return Problem(note,sites,tuple(actions),base,tuple(tables),tuple(scores),route)


def label(p,i,j):
    s = p.sites[i]
    return [i,inputs(s["old"],s["kind"])[j]]


def tests(p,remaining):
    """Actively synthesize informative local stimuli. No access to the oracle."""
    ranks = []
    for i,table in enumerate(p.base):
        seen = set()
        for j in range(len(table)):
            bits = tuple(p.tables[k][i][j] for k in remaining)
            n = sum(bits)
            if 0<n<len(bits) and bits not in seen:
                ranks.append((abs(len(bits)-2*n),i,j))
                seen.add(bits)
    return [(i,j) for _,i,j in sorted(ranks)[:5]]


def describe(p,remaining,bank,history,left,writes):
    edits = []
    for k in remaining:
        i,v = p.actions[k]
        if p.sites[i]["kind"]=="time":
            v = parse_atom(v,"time")
        elif p.sites[i]["kind"]=="compare":
            v = " ".join(parse_atom(v,"compare")[1:])
        edits.append([k,i,v])
    return dict(change=p.note, family=p.sites[0]["kind"],
                original=[(s["prefix"]+s["old"]+s["suffix"]).strip() for s in p.sites],
                edits=edits,probes=[label(p,*a) for a in bank],history=history,
                decisions_left=left,writes_left=writes)


def select_action(p,remaining,bank,mode,remaining_turns,writes):
    if mode=="balanced" and bank and len(remaining)>min(remaining_turns,writes) and remaining_turns>=3:
        return {"probe":0}
    return {"edit":max(remaining,key=lambda i:p.scores[i])}


def witness(actual,goal,reverse=False):
    """Return a single differing local stimulus. No score or rank is released."""
    indices = [(i,j) for i,table in enumerate(actual) for j in range(len(table))]
    if reverse:
        indices.reverse()
    return next(((i,j) for i,j in indices if actual[i][j]!=goal[i][j]),None)


def run(old,p,goal,policy,ask=None,*,turns=5,limit=3,feedback=True,
        reverse=False,mode="balanced",export=None):
    """Origin is restored before every new candidate. A test or rejected action costs a turn."""
    if policy not in (*METHODS,"after","once","hard") or not 1<=limit<=3 or not 1<=turns<=5:
        raise ValueError("Unknown policy or budget")
    remaining = list(range(len(p.actions)))
    events,history,versions = [],[],[]
    probes = 0
    result = "budget"
    with TemporaryDirectory() as tmp:
        d = Path(tmp) if export is None else Path(export)
        d.mkdir(exist_ok=export is None)
        (d/"v0.xml").write_bytes(old)
        for turn in range(turns):
            if not remaining or len(versions)>=limit:
                break
            left,room = turns-turn,limit-len(versions)
            bank = tests(p,remaining) if turn and left>1 and probes<2 else []
            external = (policy=="agent" or (turn==0 and (policy=="reader" or
                        (policy=="route" and p.route=="delegate"))))
            if policy=="after":
                external = turn>0
            if policy=="once":
                external = turn==1
            if policy=="hard":
                external = turn>0 and len(remaining)>room and not any(
                    e["actor"]=="model" for e in events)
            if external:
                act,fingerprint = ask(describe(p,remaining,bank,history,left,room))
            elif turn==0 and policy=="order":
                act = {"edit":remaining[0]}
            else:
                act = select_action(p,remaining,bank,mode if turn else "write",left,room)
            e = dict(turn=turn+1,actor="model" if external else "local",action=act,remaining=len(remaining))
            if external:
                e["request"] = fingerprint
            events.append(e)
            point = None
            if (set(act)=={"probe"} and type(act["probe"]) is int and 0<=act["probe"]<len(bank)):
                probes+=1
                point = bank[act["probe"]]
                e["status"] = "tested"
            elif (set(act)=={"edit"} and type(act["edit"]) is int and act["edit"] in remaining):
                k = act["edit"]
                i,value = p.actions[k]
                path = d/f"v{len(versions)+1}.xml"
                path.write_bytes(mutate((d/"v0.xml").read_bytes(),p.sites[i],value))
                buf = path.read_bytes()
                actual = reread(old,buf,p.sites,p.actions[k])
                if actual!=p.tables[k]:
                    raise ValueError("Written program disagrees with public candidate")
                versions.append(k)
                e.update(version=len(versions),base=0,digest=sha(buf),site=i,value=value)
                ce = witness(actual,goal,reverse)
                if ce is None:
                    e["status"] = result = "verified"
                    break
                e["status"] = "failed"
                remaining.remove(k)
                if feedback:
                    point = ce
            else:
                e["status"] = "invalid"
            if point is not None:
                i,j = point
                y = goal[i][j]
                e.update(stimulus=label(p,i,j),required=y)
                if e["status"]=="failed":
                    e["observed"] = actual[i][j]
                remaining = [k for k in remaining if p.tables[k][i][j]==y]
                if not remaining:
                    raise ValueError("Feedback removed every public hypothesis")
            history.append({k:v for k,v in e.items() if k in
                           ("action","status","site","value","stimulus","required","observed")})
    return dict(policy=policy,route=p.route,events=events,status=result,
                writes=len(versions),probes=probes,attempted=versions)
