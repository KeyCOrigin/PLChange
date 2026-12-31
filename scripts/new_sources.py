"""Frozen Exp43 cross-repository XML evaluation. No code from a source is run."""
import argparse
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from xml.parsers import expat
from xml.etree.ElementTree import ParseError

from plcbench.repair_xml import execute
from plcbench.slices import generate, parse, certify
from plcbench.workspace import ROOT, read, write, sha, dump
from scripts.adaptive_xml import archive, pick
from scripts.agent_xml import run, summarize
from scripts.plchange import project

OUT = ROOT/"evidence/43-xml"
FILES = ROOT/"fixtures/cross43"
LOCK = ROOT/"evidence/38-protocol/reserve.json"
CLI = ["agent_xml","build_feeds","plchange","adaptive_xml","new_sources"]
MODULES = ["workspace","slices","repair_xml","router","feedback"]


def frozen():
    paths = [ROOT/"scripts"/(k+".py") for k in CLI] + [ROOT/"plcbench"/(k+".py") for k in MODULES]
    paths += [LOCK, OUT/"design.md", ROOT/"evidence/31-corpus/tasks.json", ROOT/"evidence/36-blind/tasks.json"]
    return {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in paths}


def blob(raw):
    return hashlib.sha1(b"blob %d\0"%len(raw)+raw,usedforsecurity=False).hexdigest()


def fetch(clones):
    if (FILES/"sources.json").exists():
        raise ValueError("Already collected")
    FILES.mkdir(exist_ok=True)
    entries={}
    for repo,spec in read(LOCK).items():
        owner=repo.split("/")[0]
        folder=clones/owner
        if not folder.exists():
            subprocess.run(["git","clone","--filter=blob:none","--depth=1","--no-checkout","-q",
                            "https://github.com/"+repo+".git",str(folder)],check=True)
        def git(*args):
            return subprocess.check_output(["git","-C",folder,*args])
        rev=spec["commit"]
        if git("rev-parse","HEAD").decode().strip()!=rev:
            subprocess.run(["git","-C",folder,"fetch","--depth=1","origin",rev],check=True)
        names=git("ls-tree","--name-only",rev).decode().splitlines()
        lic=next((x for x in names if x.lower() in ("license","license.md","license.txt")),None)
        notice=git("show",rev+":"+lic) if lic else b""
        for i,(path,locked) in enumerate(sorted(spec["files"].items()),1):
            name=f"{owner}/{i}.xml"
            item=entries[name]=dict(repository=repo,path=path,commit=rev,blob=locked)
            if b"permission is hereby granted" not in notice.lower():
                item["excluded"]="license"
                continue
            data=git("show",rev+":"+path)
            if blob(data)!=locked or len(data)>2_000_000:
                item["excluded"]="source drift or size"
                continue
            item.update(license_digest=sha(notice),sha256=sha(data))
            (FILES/owner).mkdir(exist_ok=True)
            (FILES/owner/"LICENSE").write_bytes(notice)
            (FILES/name).write_bytes(data)
    write(FILES/"sources.json",entries)


def normalize(raw):
    # Explicit experiment assumption: missing negation flags denote NO contacts.
    parse(raw)
    inserts=[]
    p=expat.ParserCreate(namespace_separator="}")
    def node(tag,attrs):
        if tag.split("}")[-1]=="contact" and "negated" not in attrs:
            i=p.CurrentByteIndex
            while raw[i:i+1] not in (b" ",b"\t",b"\n",b"\r",b">",b"/"):
                i+=1
            inserts.append(i)
    p.StartElementHandler=node
    p.Parse(raw,True)
    for i in reversed(inserts):
        raw=raw[:i]+b' negated="false"'+raw[i:]
    view,nested=project(raw)
    return view, dict(added_default=len(inserts),nested=nested)


def select(directory):
    old=[t for stage in ("31-corpus","36-blind") for t in read(ROOT/"evidence"/stage/"tasks.json")]
    seen={t["template"] for t in old}
    pairs={(t["template"],tuple(t["target"])) for t in old}
    sources=read(FILES/"sources.json")
    chosen,materials,pool=[],{},{}
    covered=set()
    for repo,spec in read(LOCK).items():
        candidates=[]
        owner=repo.split("/")[0]
        for i,(path,digest) in enumerate(sorted(spec["files"].items()),1):
            name=f"{owner}/{i}.xml"
            covered.add(name)
            item=sources[name]
            if (item["repository"],item["path"],item["commit"],item["blob"])!=(repo,path,spec["commit"],digest):
                raise ValueError("Unregistered input")
            receipt=materials[name]=dict(eligible=0,skipped=[])
            if item.get("excluded"):
                receipt["rejected"]=item["excluded"]
                continue
            data=(FILES/name).read_bytes()
            if (blob(data)!=digest or sha(data)!=item["sha256"] or
                    sha((FILES/owner/"LICENSE").read_bytes())!=item["license_digest"]):
                raise ValueError("Material changed")
            try:
                view,meta=normalize(data)
                receipt.update(meta)
                options=list(generate(view,receipt["skipped"]))
            except (ValueError,ParseError,expat.ExpatError,KeyError,IndexError) as e:
                receipt["rejected"]=str(e)[:120]
                continue
            receipt.update(eligible=len(options),view_sha=sha(view))
            if not options:
                continue
            (directory/owner).mkdir(exist_ok=True)
            (directory/name).write_bytes(view)
            for task,feed,edits in options:
                task.update(file=name,signals=len(feed.signals),contacts=len(feed.sites),
                            seen_template=task["template"] in seen,
                            seen_pair=(task["template"],tuple(task["target"])) in pairs)
                candidates.append((task,feed,edits))
        keep=set()
        for task,feed,edits in sorted(candidates,key=lambda r:(
                r[0]["seen_template"],r[0]["seen_pair"],-r[0]["signals"],r[0]["id"])):
            if task["template"] in keep or task["id"] in pool:
                continue
            raw=(directory/task["file"]).read_bytes()
            task["witness"]=certify(raw,task,feed,edits)
            pool[task["id"]]=task
            keep.add(task["template"])
            chosen.append(task["id"])
            if len(keep)==2:
                break
    if covered!=set(sources):
        raise ValueError("Roster drift")
    cfg=dict(cohort="43-xml-first",seed=0,feedback=[True],tasks=chosen,
             policies=["first","rule","limit2","qwen-one","deepseek-one"])
    return {"tasks.json":list(pool.values()),"intake.json":materials,"runs/design.json":cfg}


def locked():
    if read(OUT/"freeze.json")!=frozen():
        raise ValueError("Frozen policy drift")


def replay(register=False,live=False):
    locked()
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        roster=select(root)
        for path,content in roster.items():
            target=OUT/path
            if register:
                if target.exists():
                    raise FileExistsError(target)
                target.parent.mkdir(exist_ok=True)
                write(target,content)
            if read(target)!=content:
                raise ValueError("Selection drift")
        if register:
            print("Selection",len(roster["tasks.json"]))
            return
        if live and (OUT/"seal.json").exists():
            raise ValueError("First evaluation closed")
        run(OUT/"runs",live, "0.065",root,OUT)
        rows=[]
        for task in roster["tasks.json"]:
            data=(root/task["file"]).read_bytes()
            rows.append(execute(data,task,"adaptive",chooser=lambda obs:pick(obs,"adaptive")))
        archive(OUT/"adaptive.jsonl.gz","".join(dump(r)+"\n" for r in rows).encode(),live)
        if live:
            write(OUT/"adaptive.json",summarize(rows))
        if read(OUT/"adaptive.json")!=summarize(rows):
            raise ValueError("Adaptive score drift")
        print("adaptive",summarize(rows))
        digest={str(p.relative_to(OUT)):sha(p.read_bytes()) for p in sorted(OUT.rglob("*"))
                if p.is_file() and p.name!="seal.json" and p.suffix in (".json",".gz")}
        if live:
            write(OUT/"seal.json",digest)
        if digest!=read(OUT/"seal.json"):
            raise ValueError("Sealed data changed")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    args=p.add_mutually_exclusive_group()
    args.add_argument("--freeze",action="store_true")
    args.add_argument("--collect",type=Path)
    args.add_argument("--live",action="store_true")
    a=p.parse_args()
    if a.freeze:
        if (OUT/"freeze.json").exists():
            raise ValueError("Already frozen")
        write(OUT/"freeze.json",frozen())
    else:
        if a.collect:
            locked()
            a.collect.mkdir(exist_ok=True,parents=True)
            fetch(a.collect)
        replay(bool(a.collect),a.live)
