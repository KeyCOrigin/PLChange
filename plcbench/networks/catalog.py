"""Bounded project isolation, typed records and cyclic tasks. No expansion of entities or links."""
from collections import defaultdict
from pathlib import PurePosixPath as Path
import re
from xml.etree import ElementTree as ET

from .linked import xml,enumeration
from .callgraph import cleaned,IDENT,DECL,Project
from .flow import declarations

SIDES=(".tcdut",".tctto",".plcproj")
ERRORS=(ValueError,KeyError,ET.ParseError,UnicodeError,RecursionError)


def scopes(files):
    manifests=sorted(k for k in files if k.lower().endswith(".plcproj"))
    if not manifests:
        yield None,files,["no_manifest"]
        return
    for path in manifests:
        selected={}
        missing=[]
        try:
            for node in xml(files[path]).iter():
                if node.tag.split("}")[-1]!="Compile":
                    continue
                ref=Path(node.attrib["Include"].replace("\\","/"))
                name=str(Path(path).parent/ref)
                if ref.is_absolute() or ".." in ref.parts or name not in files:
                    missing.append(name)
                else:
                    selected[name]=files[name]
        except ERRORS:
            yield path,{},["manifest_parse"]
            continue
        yield path,selected,sorted(missing)


def schedule(raw):
    task,=[n for n in xml(raw).iter() if n.tag.split("}")[-1]=="Task"]
    for n in task.iter():
        n.tag=n.tag.split("}")[-1]
    period=int(task.findtext("CycleTime","0"))
    priority=int(task.findtext("Priority","-1"))
    roots=[n.findtext("Name","").strip().lower() for n in task.findall("PouCall")]
    if period<=0 or priority<0 or not roots or not all(roots):
        raise ValueError("task_format")
    unit=bool(re.search(rb"<!--\s*CycleTime in micro\s*seconds\.?\s*-->",raw,re.I))
    return dict(name=task.attrib["Name"],cycle=period,us=period if unit else None,
                priority=priority,roots=roots)


def record(text):
    m=re.fullmatch(r"\s*type\s+("+IDENT+r")\s*:\s*struct\b(.*?)\bend_struct\s*;?\s*end_type\s*;?\s*",text,re.S)
    if not m:
        raise ValueError("unsupported_record")
    fields={}
    pos=0
    for d in DECL.finditer(m[2]):
        if m[2][pos:d.start()].strip():
            raise ValueError("unsupported_member")
        for k in d[1].split(","):
            name=k.strip()
            if name in fields:
                raise ValueError("duplicate_member")
            fields[name]=dict(type=d[2],value=d[3])
        pos=d.end()
    if not fields or m[2][pos:].strip():
        raise ValueError("incomplete_record")
    return m[1],fields


def metadata(fs):
    tasks=[]
    types=defaultdict(list)
    issues=[]
    for path,raw in sorted(fs.items()):
        ext=Path(path).suffix.lower()
        try:
            if ext==".tctto":
                tasks.append(dict(file=path,**schedule(raw)))
            if ext==".tcdut":
                decl,=[e.text or "" for e in xml(raw).iter() if e.tag.split("}")[-1]=="Declaration"]
                if re.search(r"\bstruct\b",cleaned(decl)):
                    ty,fields=record(cleaned(decl))
                    types[ty].append(("record",fields))
                else:
                    ty,values=enumeration(raw)
                    types[ty].append(("enum",values))
            if ext in (".st",".iecst"):
                for m in re.finditer(r"\btype\s+"+IDENT+r"\s*:\s*struct\b.*?\bend_type\b",cleaned(raw.decode("utf-8-sig")),re.S):
                    ty,fields=record(m[0])
                    types[ty].append(("record",fields))
        except ERRORS as exc:
            issues.append(dict(file=path,error=str(exc)[:80]))
    for k,v in types.items():
        if len(v)>1:
            issues.append(dict(type=k,error="duplicate_type"))
    return tasks,{k:v[0] for k,v in types.items() if len(v)==1},issues


def expand(u,types):
    """Expand simple named fields, preserving port direction and checking enum defaults."""
    fields,_=declarations(u)
    output={}
    def add(k,d,parents):
        ty=d["type"]
        if len(output)>=4096 or len(parents)>6 or ty in parents:
            raise ValueError("type_limit")
        if ty in types:
            kind,body=types[ty]
            if kind=="record" and not d.get("value"):
                for member,sub in body.items():
                    add(k+"."+member,dict(d,**sub),parents+(ty,))
            elif kind=="enum" and (d.get("value") or 0 in body.values()):
                d=dict(d,type="int")
        output[k]=d
    for k,d in fields.items():
        add(k,d,())
    for ty,(kind,body) in types.items():
        if kind!="enum" or ty in fields:
            continue
        pattern=re.compile(r"(?<![\w.])"+re.escape(ty)+r"\.("+IDENT+r")(?![\w.])")
        def number(m):
            return str(body[m[1]]) if m[1] in body else m[0]
        u.src=pattern.sub(number,u.src)
        for d in output.values():
            if d.get("value"):
                d["value"]=pattern.sub(number,d["value"])
    u.variables=output


def build(fs,*,records=True,timing=True):
    tasks,types,issues=metadata(fs)
    project=Project({k:v for k,v in fs.items() if not k.lower().endswith(SIDES)})
    use={k:v for k,v in types.items() if (records or v[0]!="record") and k not in project.defs}
    sizes=0
    for u in project.all():
        before=len(u.variables)
        try:
            expand(u,use)
            sizes+=sum("." in k for k in u.variables)
        except ERRORS:
            issues.append(dict(file=u.file,error="type_expansion",symbols=before))
    pending=[]
    if timing:
        for u in project.all():
            for k,d in u.variables.items():
                if d["type"]!="time" or d["kind"]!="var_input" or d["value"] or "." in k:
                    continue
                paths=project.contexts(u)
                values={project.resolve(u,k,path,err)["ms"] for path,err in paths}
                if len(values)==1 and None not in values and all(path for path,_ in paths):
                    pending.append((d,next(iter(values))))
        for d,ms in pending:
            d["value"]=f"t#{ms}ms"
    return project,dict(tasks=tasks,types={k:v[0] for k,v in types.items()},members=sizes,
                        time_bindings=len(pending),issues=issues)
