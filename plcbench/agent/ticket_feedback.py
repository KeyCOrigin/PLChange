"""Feedback release, targeted probes and method-aware ordering for ST work items."""
import difflib
import re

from ..core.data import sha, write
from .issue_st import check_patch, same
from .ticket_context import intervals, order
from .ticket_repair import distinguish, suggest


def discrepancy(goal,last=False):
    ordered=goal["rows"][::-1] if last else goal["rows"]
    for n,(x,a,b) in enumerate(ordered,1):
        if not same(a,b):
            return dict(inputs=x,observed=a,expected=b),n
    raise ValueError("No failing test")


def visible(bad,arm):
    if arm=="names":
        return dict(inputs={n:(False if type(v) is bool else 0) for n,v in bad["inputs"].items()})
    if arm=="outputs" and bad["inputs"]:
        return {}
    return bad


def submit(p,old,goals,action,out):
    ix=action.get("file",-1)
    if "line" not in action or not 0<=ix<len(p.files):
        return dict(action,result="invalid")
    out.mkdir(parents=True,exist_ok=True)
    path=out/(str(ix)+".xml")
    original=old[p.files[ix]]
    (out/"before.xml").write_bytes(original)
    e=dict(action)
    try:
        r=check_patch(original,path,action["line"],action["value"],goals)
    except ValueError:
        e["result"]="invalid"
    else:
        e.update(result="failed" if r["bad"] else "passed",**r)
    if path.exists():
        e["digest"]=sha(path.read_bytes())
        delta=difflib.unified_diff(original.decode().splitlines(True),path.read_bytes().decode().splitlines(True),
                                  "before.xml",path.name,n=2)
        (out/"patch.diff").write_bytes("".join(delta).encode())
    return e


def repair(arm,p,old,goals,note,session,openings,dest):
    """The controller only receives the filtered measurements, never the goal tables."""
    dest.mkdir(exist_ok=True,parents=True)
    events,obs,used=[],[],set()
    test=next(iter(goals.values()))
    if arm in ("local_first","model_first"):
        opening=openings["write_binary" if arm=="model_first" else "local_binary"][0]
        a={k:v for k,v in opening.items() if k in ("file","line","value")}
        e=submit(p,old,goals,a,dest/"1")
        if "line" in a:
            used.add((a["file"],a["line"],a["value"]))
        e.update(type="write",calls=len(opening["calls"]),reuse=opening["calls"])
        if e.get("digest")!=opening.get("digest"):
            raise ValueError("Different first submission")
        events.append(e)
        if e.get("bad"):
            obs.append(e["bad"])
    else:
        bad,n=discrepancy(test,arm=="last")
        released=visible(bad,arm)
        obs.append(released)
        events.append(dict(type="baseline",checked=n,shown=released))
    while len(events)<3 and events[-1].get("result")!="passed":
        if not obs:
            bad,n=discrepancy(test)
            obs.append(bad)
            events.append(dict(type="baseline",checked=n,shown=bad))
            continue
        options=suggest(p,note,obs,used)
        if arm=="probe" and len(events)==1:
            point=distinguish(options,obs[0]["inputs"])
            if point:
                match=next(((x,y) for x,_,y in test["rows"] if x==point),None)
                if match is None:
                    events.append(dict(type="probe",query=point,result="unavailable"))
                else:
                    seen=dict(inputs=point,expected=match[1])
                    events.append(dict(type="probe",query=point,result="tested",shown=seen))
                    obs.append(seen)
                continue
        request=[]
        action=options[0] if options else {}
        if arm=="model_after" and len(events)==1:
            ix=action.get("file",p.rank(note,[])[0])
            feedback=[dict(result="original failed",bad=obs[0])]
            answer,key=session.ask(p.writer(ix,note,feedback),sites=p.sites[ix])
            request=[key]
            action=dict(answer,file=ix)
        if not action:
            events.append(dict(type="abstain",result="empty"))
            break
        if "line" in action:
            used.add((action["file"],action["line"],action["value"]))
        e=submit(p,old,goals,action,dest/str(len(events)+1))
        e.update(type="write",options=len(options),calls=len(request),requests=request)
        events.append(e)
        if e.get("bad") and arm not in ("names","outputs") and e["bad"]["inputs"].keys()==obs[0].get("inputs",{}).keys():
            obs.append(dict(inputs=e["bad"]["inputs"],expected=e["bad"]["expected"]))
    write(dest/"events.json",events)
    return events


def mask(mode,old_names,point):
    x=point["inputs"]
    if mode=="no_outputs":
        return {"inputs":x}
    if mode=="old_operands":
        return dict(point,inputs={k:v for k,v in x.items() if k in old_names})
    if mode=="no_inputs":
        return dict(point,inputs={})
    return point


def strip_methods(old,text):
    labels={s.lower() for buf in old.values() for a,b,s in intervals(buf)}
    return re.sub(r"(?<!\w)[a-zA-Z_]\w*(?!\w)",lambda m:" " if m.group().lower() in labels else m.group(),text)


def choose(p,old,text,observations,used,context):
    original=suggest(p,text,observations,used)
    return order(p,old,original,text) if context else original


def run(p,old,goals,text,dest,mode="methods",initial=None,limit=2,release=None):
    if mode=="no_text":
        text=""
    if mode=="no_methods":
        text=strip_methods(old,text)
    bad,checked=initial or discrepancy(next(iter(goals.values())))
    if release:
        bad=release(bad)
    observations=[bad]
    events=[dict(type="baseline",shown=bad,checked=checked)]
    used=set()
    for step in range(1,limit+1):
        options=choose(p,old,text,observations,used,mode!="baseline")
        if not options:
            events.append(dict(type="abstain",result="empty"))
            break
        action=options[0]
        used.add((action["file"],action["line"],action["value"]))
        e=submit(p,old,goals,action,dest/str(step+1))
        e.update(type="write",options=len(options),calls=0,requests=[])
        events.append(e)
        if e["result"]=="passed":
            break
        b=e.get("bad")
        if release and b:
            b=release(b)
            e["shown"]=b
        if b and b["inputs"].keys()==bad["inputs"].keys():
            observations.append({k:b[k] for k in ("inputs","expected") if k in b})
    dest.mkdir(exist_ok=True,parents=True)
    write(dest/"events.json",events)
    return events
