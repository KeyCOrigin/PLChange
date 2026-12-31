"""One ticket, bounded candidate edits and optional logged model choices."""
import difflib
import re

from ..core.data import dump, sha, write
from .issue_st import check_patch, parse
from .router import request
from .ticket_agent import decode, expression_only, rule_edit

MODEL = "deepseek"
SENSITIVE=re.compile(r"(?i)(?:sk-or-\w+-|github_pat_|gh[pousr]_\w{15}|bearer\s+[\w.-]{20}|private key-----|"
                     r"password\s*:?=\s*['" + '"' + r"]\w{4})")


def clean(msg):
    if SENSITIVE.search(msg):
        raise ValueError("Sensitive text refused")
    return re.sub(r"https?://\S+|[\w.+-]+@[\w.-]+|\b(?:\d{1,3}\.){3}\d{1,3}\b","[redacted]",msg).strip()


class Session:
    def __init__(self,tag,router=None,existing=None,model=MODEL,unwrap=False):
        self.tag,self.router,self.model=tag,router,model
        self.unwrap=unwrap
        self.logs={} if existing is None else existing

    def ask(self,prompt,locate=False,sites=()):
        clean(prompt)
        key=sha(dump(request(self.model,prompt)).encode())
        if key not in self.logs:
            if self.router is None:
                raise ValueError(f"No cached decision {key}")
            res=self.router.call(self.model,prompt,self.tag)
            if res["request"]!=key:
                raise ValueError("Bad receipt")
            answer=res.get("answer","")
            action=decode(answer,["file"] if locate else ["line","value"])
            unwrapped=False
            if "value" in action:
                try:
                    if self.unwrap:
                        action,unwrapped=expression_only(action,sites)
                    else:
                        parse(action["value"])
                except ValueError:
                    action={}
            self.logs[key]=dict(action=action,response_sha=sha(answer.encode()),
                                **{k:v for k,v in res.items() if k not in ("answer","request")})
            if unwrapped:
                self.logs[key]["unwrapped"]=True
        return self.logs[key]["action"],key


def observe(event,signal):
    shown={k:v for k,v in event.items() if k in ("file","line","value")}
    shown["result"]="rejected"
    if signal=="witness" and "bad" in event:
        shown["bad"]=event["bad"]
    return shown


def episode(p,old,goals,text,mode,signal,session,out,reverse=False,turns=3,fixed=None):
    out.mkdir(parents=True,exist_ok=True)
    events,feedback=[],[]
    for turn in range(turns):
        e={"calls":[],"turn":turn+1}
        events.append(e)
        if fixed is not None:
            ix=fixed
        elif mode in ("locate","agent"):
            loc,key=session.ask(p.locator(text,feedback,reverse),True)
            ix=loc.get("file",-1)
            e["calls"].append(key)
        else:
            ix=p.rank(text,feedback)[0]
        e["file"]=ix
        if not 0<=ix<len(p.files):
            e["result"]="invalid_file"
        else:
            name=p.files[ix]
            if mode in ("write","agent"):
                act,key=session.ask(p.writer(ix,text,feedback,reverse),sites=p.sites[ix])
                e["calls"].append(key)
            else:
                act=rule_edit(p,ix,text,feedback)
            e.update(act)
            step=out/str(turn+1)
            step.mkdir(exist_ok=True)
            path=step/(str(ix)+".xml")
            if not act:
                e["result"]="invalid_edit"
            elif any((a["file"],a.get("line"),a.get("value"))==(ix,act["line"],act["value"])
                     for a in events[:-1]):
                e["result"]="repeated"
            else:
                original=old[name]
                (step/"before.xml").write_bytes(original)
                try:
                    result=check_patch(original,path,act["line"],act["value"],goals)
                except ValueError:
                    e["result"]="invalid_edit"
                else:
                    e["checked"]=result["checked"]
                    if result["bad"]:
                        e.update(result="failed",bad=result["bad"])
                    else:
                        e["result"]="passed"
                if path.exists():
                    e["digest"]=sha(path.read_bytes())
                    delta=difflib.unified_diff(original.decode().splitlines(True),
                        path.read_bytes().decode().splitlines(True),"before.xml",path.name,n=2)
                    (step/"patch.diff").write_bytes("".join(delta).encode())
        if e["result"]=="passed":
            break
        feedback.append(observe(e,signal))
    write(out/"events.json",events)
    return events
