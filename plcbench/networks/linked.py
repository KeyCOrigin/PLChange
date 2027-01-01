"""Optional project-bounded declarations for post-freeze regressions. No field becomes a new port."""
from pathlib import PurePosixPath as Path
import re
from xml.etree import ElementTree as ET
from .callgraph import Project,cleaned,IDENT,units
from .projection import extract


def xml(raw):
    if len(raw)>512000 or b"\x00" in raw or b"<!DOCTYPE" in raw.upper():
        raise ValueError("xml_bounds")
    return ET.fromstring(raw.decode("utf-8-sig"))


def members(path,raw):
    result=set()
    for el in xml(raw).iter():
        if el.tag.split("}")[-1]!="Compile":
            continue
        name=Path(el.attrib["Include"].replace("\\","/"))
        if name.is_absolute() or ".." in name.parts:
            continue
        result.add(str(Path(path).parent/name))
    return result


def enumeration(raw):
    decl,=[e.text for e in xml(raw).iter() if e.tag.split("}")[-1]=="Declaration"]
    s=cleaned(decl)
    m=re.fullmatch(r"\s*type\s+("+IDENT+r")\s*:\s*\(([^()]*)\)\s*(?:int)?\s*;\s*end_type\s*;?\s*",s,re.S)
    if not m:
        raise ValueError("unsupported_dut")
    items={}
    value=0
    for row in m[2].split(","):
        a=re.fullmatch(r"\s*("+IDENT+r")\s*(?::=\s*([0-9]+))?\s*",row)
        if not a or a[1] in items:
            raise ValueError("bad_enum")
        if a[2]:
            value=int(a[2])
        if value in items.values() or value>32767:
            raise ValueError("enum_alias")
        items[a[1]]=value
        value+=1
    return m[1],items


def resolve(fs,extra,*,types=True,timing=True,scoped=True):
    descriptors={k:members(k,v) for k,v in extra.items() if k.lower().endswith(".plcproj")}
    if len(descriptors)>1:
        raise ValueError("select_one_project")
    scope=next(iter(descriptors.values()),set())
    if descriptors and not scope:
        raise ValueError("empty_project")
    selected=({k:v for k,v in fs.items() if k in scope} if descriptors and scoped else fs)
    p=Project(selected)
    bindings=[]
    for name,text in extra.items():
        if not types or descriptors and name not in scope:
            continue
        if name.lower().endswith(".tcdut"):
            ty,values=enumeration(text)
            pattern=re.compile(r"(?<![\w.])"+re.escape(ty)+r"\.("+IDENT+r")(?![\w.])")
            def number(m):
                return str(values[m[1]]) if m[1] in values else m[0]
            for u in p.all():
                if ty in u.variables or ty in p.defs:
                    continue
                fields=[k for k,d in u.variables.items() if d["type"]==ty]
                if not fields:
                    continue
                for k in fields:
                    d=u.variables[k]
                    d["type"]="int"
                    if d["value"]:
                        d["value"]=pattern.sub(number,d["value"])
                    elif 0 not in values.values():
                        raise ValueError("ambiguous_default")
                u.src=pattern.sub(number,u.src)
                bindings.append(dict(kind="enum",unit=u.name,file=name,values=values,fields=fields))
        elif not Path(name).suffix:
            decl,=list(units(name,text))
            if decl.kind!="global":
                raise ValueError("expected_global")
            prefix=decl.name+"."
            targets=[u for u in p.all() if prefix in u.src]
            if len(targets)!=1 or targets[0].kind!="program" or decl.name in targets[0].variables:
                raise ValueError("shared_namespace")
            target=targets[0]
            for k,d in decl.variables.items():
                if d["type"]=="bool" and d["kind"]=="var_global":
                    target.variables[prefix+k]=dict(d,kind="var")
                    bindings.append(dict(kind="global",file=name,unit=target.name,field=prefix+k,
                                         initial=d["value"]))
    if timing:
        pending=[]
        for u in p.all():
            for key,d in u.variables.items():
                if d["type"]!="time" or d["kind"]!="var_input" or d["value"] is not None:
                    continue
                paths=p.contexts(u)
                results=[p.resolve(u,key,path,error) for path,error in paths]
                choices={r["ms"] for r in results}
                if len(choices)==1 and None not in choices and all(path for path,_ in paths):
                    value=next(iter(choices))
                    pending.append((d,f"t#{value}ms"))
                    bindings.append(dict(kind="preset",unit=u.name,field=key,ms=value,origins=results))
        for var,value in pending:
            var["value"]=value
    return dict(extract(p,extended=True),bindings=bindings,project=list(descriptors),
                member_entries=len(scope),missing_members=sorted(scope-set(selected)-set(extra)))
