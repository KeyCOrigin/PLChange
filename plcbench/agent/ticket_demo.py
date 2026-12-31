"""Run an issue against a TwinCAT source directory with or without reference files."""
import argparse
import difflib
from pathlib import Path
import re

from ..core.data import ROOT, write, sha
from .issue_st import aligned, scan
from .ticket_agent import Project, rule_edit, excerpt
from .ticket_context import review
from .ticket_repair import meta
from .ticket_feedback import mask, repair, run as methods_run
from .ticket_run import clean, Session, episode
from .router import Router

CACHE = ROOT / ".plchange-evidence/agent"
EXT = (".tcpou", ".tcgvl", ".tcdut")


def source(path):
    return (path.lower().endswith(EXT) and not re.search(r"(?i)(^|[/_.-])(?:tests?|tcunit)|tests?[/_.-]",path)
            and not re.search(r"[\x00-\x1f]|(^|/)\.\.(/|$)",path))


def load(directory):
    directory=directory.resolve(strict=True)
    if not directory.is_dir():
        raise ValueError("Use a directory of TwinCAT files")
    mapping={}
    for path in sorted(directory.rglob("*")):
        name=path.relative_to(directory).as_posix()
        if (not source(name) or path.is_symlink() or not path.is_file()
                or not path.resolve().is_relative_to(directory)):
            continue
        mapping[name]=path.read_bytes()
    if not mapping:
        raise ValueError("No supported PLC units found")
    return mapping


def propose(project,old,text,session,out,model):
    """This path has no reference data, acceptance predicate, or automatic deployment."""
    if model:
        loc,key=session.ask(project.locator(text,[]),True)
        ix=loc.get("file",-1)
    else:
        ix=project.rank(text,[])[0]
    if not 0<=ix<len(project.files):
        return dict(status="invalid_file")
    name=project.files[ix]
    if model:
        action,_=session.ask(project.writer(ix,text,[]),sites=project.sites[ix])
    else:
        action=rule_edit(project,ix,text,[])
    site=next((s for s in project.sites[ix] if s.line==action.get("line")),None)
    if not site or action["value"]==site.text:
        return dict(status="no_edit",file=name)
    before=old[name]
    buf=site.replace(before.decode(),action["value"]).encode()
    after=next((s for s in scan(buf) if s.line==site.line),None)
    if not after or after.text!=action["value"] or after.replace(buf.decode(),site.text).encode()!=before:
        return dict(status="scope_rejected",file=name)
    delta=difflib.unified_diff(before.decode().splitlines(True),buf.decode().splitlines(True),
                               "before.xml","proposal.xml",n=2)
    (out/"before.xml").write_bytes(before)
    (out/"proposal.xml").write_bytes(buf)
    (out/"patch.diff").write_bytes("".join(delta).encode())
    return dict(status="unverified",file=name,before=sha(before),proposed=sha(buf),**action)


def work(project,issue,out,reference=None,method=None,live=False):
    if out.exists() or any(out.resolve().is_relative_to(p.resolve()) for p in (project,reference) if p):
        raise ValueError("Choose a new output directory outside the sources")
    old=load(project)
    text=excerpt(clean(issue.read_text(encoding="utf8")))
    if not text:
        raise ValueError("Provide an issue description")
    files=sorted(old)
    p=Project(files,old)
    method=method or ("methods" if reference else "local")
    valid=("methods","redacted","preflight","probe","model_after","local","agent","write","locate") if reference else ("local","agent")
    if method not in valid:
        raise ValueError("Requested policy requires a reference")
    network=method not in ("local","methods","redacted","preflight","probe")
    if network and not live:
        raise ValueError("Use --live only if the ticket and project excerpts can be sent to OpenRouter")
    if network and any(clean(s)!=s for s in p.names):
        raise ValueError("Cannot send these file names")
    router=Router(CACHE/"demo-ledger","0.20") if network else None
    session=Session("user/"+sha(text.encode()),router,unwrap=True)
    goals={}
    warnings=[]
    if reference:
        accepted=load(reference)
        for i,path in enumerate(files):
            if path in accepted and old[path]!=accepted[path]:
                for s,fixed,g in aligned(old[path],accepted[path]):
                    goals[(str(i)+".xml",s.line)]=g
                    scope=review(path,old[path],accepted[path],s,fixed)
                    if s.key.endswith(":=") and meta(s.text)[1] and not meta(fixed.text)[1]:
                        scope["flags"].append("variable_to_constant")
                    if scope["flags"]:
                        warnings.append(dict(file=path,**scope))
        if not goals:
            raise ValueError("Need a corresponding path with an executable expression change")
    out.mkdir(parents=True)
    write(out/"index.json",[dict(index=i,path=name,sha=sha(old[name]),sites=len(p.sites[i]))
                            for i,name in enumerate(files)])
    if reference is None:
        result=propose(p,old,text,session,out,network)
    else:
        dest=out/"attempts"
        if method in ("methods","redacted"):
            release=None
            if method=="redacted":
                f,n=next(iter(goals))
                names=meta(next(s.text for s in p.sites[int(f[:-4])] if s.line==n))[1]
                release=lambda point:mask("old_operands",names,point)
            events=methods_run(p,old,goals,text,dest,release=release)
        elif method in ("preflight","probe","model_after"):
            events=repair(method,p,old,goals,text,session,{},dest)
        else:
            events=episode(p,old,goals,text,method,"witness",session,dest)
        last=events[-1]
        success=last.get("result")=="passed"
        status="one_expression_verified" if success else "unresolved"
        result=dict(status="review_required" if warnings else status,local_match=success,
                    actions=len(events),targets=len(goals),method=method,scope_warnings=warnings,
                    multiple_targets=len(goals)>1)
        if success:
            result.update(file=files[last["file"]],line=last["line"],value=last["value"])
    write(out/"summary.json",result)
    write(out/"receipts.json",session.logs)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("project","issue","reference","out"):
        p.add_argument("--"+key,type=Path,required=key!="reference")
    p.add_argument("--method",choices=("local","agent","write","locate","methods","redacted","preflight","probe","model_after"))
    p.add_argument("--live",action="store_true",help="Allow the selected model policy to send source excerpts")
    a=p.parse_args()
    print(work(a.project,a.issue,a.out,a.reference,a.method,a.live))


if __name__=="__main__":
    main()
