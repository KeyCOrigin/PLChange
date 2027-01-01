"""Offline, scope-aware ST/SCL/TwinCAT call paths. Never execute input files."""
from collections import defaultdict
from dataclasses import dataclass,field
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from ..core.data import sha
from .chains import NAME,preset
from .extract import IDENT

HIDE = re.compile(r"""(?s)\(\*.*?\*\)|//[^\n]*|\{[^}]*\}|'(?:[^']|'')*'|"[^"]*" """,re.X)
HEADER = re.compile(r"(?im)^[ \t]*(function_block|program|function|data_block)\s+("+IDENT+r")\b")
VARS = re.compile(r"\b(var(?:_input|_in_out|_output|_global|_temp|_stat|_external)?)\b"
                  r"(\s+(?:constant|retain|non_retain)\b)?(.*?)\bend_var\b",re.S)
DECL = re.compile(r"(?<![\w.])("+IDENT+r"(?:\s*,\s*"+IDENT+r")*)\s*:\s*("+NAME+r")"
                  r"(?:\s*:=\s*([^;]*))?\s*;")
CALL = re.compile(r"(?<![\w.])("+NAME+r")\s*\(([^;]{0,8192})\)\s*;")
WRITE = re.compile(r"(?<![\w.])("+NAME+r")\s*:=\s*([^;]*);")
FB = ("ton","tof","r_trig","f_trig")


def cleaned(source):
    def replace(m):
        s=m[0]
        if s.startswith('"') and re.fullmatch(IDENT,s[1:-1]):
            return s[1:-1]
        return re.sub(r"[^\n]"," ",s)
    text=HIDE.sub(replace,source.lower())
    if any(x in text for x in ("(*","*)",'"',"'")):
        raise ValueError("unsupported_quoting")
    return re.sub(r"(?<![\w.])#(?=[a-z_])","",text)


def chunks(filename,raw):
    if len(raw)>512000 or b"\x00" in raw or b"<!DOCTYPE" in raw.upper():
        raise ValueError("unsupported_encoding_or_size")
    text=raw.decode("utf-8-sig").replace("\r\n","\n")
    ext=Path(filename).suffix.lower()
    if ext in (".tcpou",".tcgvl"):
        root=ET.fromstring(text)
        for n in root.iter():
            n.tag=n.tag.split("}")[-1]
        units=list(root.iter("POU"))+list(root.iter("GVL"))
        for node in units:
            head=node.findtext("Declaration") or ""
            body=node.findtext("Implementation/ST") or ""
            yield node.get("Name",Path(filename).stem),head+"\n"+body,True
    else:
        yield Path(filename).stem,text,False


def arguments(s):
    """Split named inputs at depth zero. Keep nested expressions opaque."""
    parts=[]
    pos=depth=0
    for i,c in enumerate(s+","):
        if c=="(":
            depth+=1
        elif c==")":
            depth-=1
        elif c=="," and depth==0:
            parts.append(s[pos:i])
            pos=i+1
        if depth<0:
            raise ValueError("unbalanced_call")
    if depth:
        raise ValueError("unbalanced_call")
    result={}
    for item in parts:
        if not item.strip() or re.fullmatch(r"\s*"+IDENT+r"\s*=>.*",item,re.S):
            continue
        m=re.fullmatch(r"\s*("+IDENT+r")\s*:=\s*(.+?)\s*",item,re.S)
        if not m or m[1] in result:
            raise ValueError("unnamed_or_duplicate")
        result[m[1]]=m[2]
    return result


@dataclass
class Unit:
    name:str
    file:str
    src:str
    offset:int
    kind:str
    xml:bool
    variables:dict=field(default_factory=dict)
    calls:list=field(default_factory=list)
    writes:dict=field(default_factory=lambda:defaultdict(list))

    def loc(self,pos):
        return dict(file=self.file,unit=self.name,line=self.offset+1+self.src.count("\n",0,pos),
                    coordinates="declaration+body" if self.xml else "file")


def parse(u):
    for region in VARS.finditer(u.src):
        for m in DECL.finditer(region[3]):
            for name in m[1].split(","):
                name=name.strip()
                if name in u.variables:
                    u.variables[name]=dict(kind="duplicate",type="",value=None)
                    continue
                cat="constant" if (region[2] or "").strip()=="constant" else region[1]
                u.variables[name]=dict(kind=cat,type=m[2],value=m[3],loc=u.loc(region.start(3)+m.start()))
    body=VARS.sub(lambda m:re.sub(r"[^\n]"," ",m[0]),u.src)
    for m in CALL.finditer(body):
        # Ignore arbitrary expressions. A bad named invocation blocks that route.
        typ=u.variables.get(m[1],{}).get("type","").split(".")[-1]
        try:
            actual=arguments(m[2])
        except ValueError:
            actual=None
        u.calls.append(dict(instance=m[1],type=typ,actual=actual,loc=u.loc(m.start()),pos=m.start()))
    spans=iter((c["pos"],body.find(";",c["pos"])) for c in u.calls)
    lo,hi=next(spans,(len(body),len(body)))
    for m in WRITE.finditer(body):
        # Invocation inputs are formal arguments, not writes to a local of that name.
        while hi<m.start():
            lo,hi=next(spans,(len(body),len(body)))
        if lo<=m.start()<=hi:
            continue
        u.writes[m[1]].append((m[2].strip(),u.loc(m.start())))
    for target in re.finditer(r"=>\s*("+NAME+r")\b",body):
        u.writes[target[1]].append((None,u.loc(target.start())))
    return u


def units(filename,raw):
    for fallback,s,xml in chunks(filename,raw):
        src=cleaned(s)
        starts=list(HEADER.finditer(src))
        if not starts and re.search(r"\bvar_global\b",src):
            yield parse(Unit(fallback.lower(),filename,src,0,"global",xml))
        for i,h in enumerate(starts):
            end=starts[i+1].start() if i+1<len(starts) else len(src)
            section=src[h.start():end]
            finish=re.search(r"\bend_"+h[1]+r"\b",section)
            if finish:
                section=section[:finish.end()]
            yield parse(Unit(h[2],filename,section,src.count("\n",0,h.start()),h[1],xml))


def literal(x):
    if not x or not re.fullmatch(r"(?:time|t)#(?:\d+(?:\.\d{1,6})?(?:ms|d|h|m|s)_?)+",x.strip()):
        return None
    parts=re.findall(r"ms|d|h|m|s",x.strip().split("#",1)[1])
    order=[("d","h","m","s","ms").index(t) for t in parts]
    if x.strip().endswith("_") or order!=sorted(set(order)):
        return None
    try:
        value=preset(x.strip())
    except (TypeError,ValueError,OverflowError):
        return None
    return value if type(value) is int else None


def result(status,steps,value=None):
    return dict(status=status,ms=value,steps=steps)


class Project:
    def __init__(self,files):
        self.defs=defaultdict(list)
        self.sources=[]
        self.parents=defaultdict(list)
        self.writers=defaultdict(list)
        for path,raw in sorted(files.items()):
            row=dict(path=path,sha256=sha(raw))
            try:
                parsed=list(units(path,raw))
            except (ET.ParseError,UnicodeError,ValueError,RecursionError) as exc:
                row.update(error=type(exc).__name__)
                parsed=[]
            row.update(units=len(parsed))
            self.sources.append(row)
            for u in parsed:
                self.defs[u.name].append(u)
        for u in self.all():
            for call in u.calls:
                if call["type"] in self.defs:
                    self.parents[call["type"]].append((u,call))
            for key,sites in u.writes.items():
                if u.kind!="data_block" or "." in key and key.split(".")[0] in self.defs:
                    self.writers[key].extend(loc for _,loc in sites)

    def all(self):
        return (u for group in self.defs.values() for u in group)

    def paths(self,u,seen=()):
        if len(self.defs[u.name])!=1:
            yield [],"ambiguous_unit"
        elif u.name in seen:
            yield [],"recursive"
        elif len(seen)>=12:
            yield [],"depth_limit"
        elif not self.parents[u.name]:
            yield [],None
        else:
            for parent,call in self.parents[u.name]:
                for tail,error in self.paths(parent,seen+(u.name,)):
                    yield [(parent,call),*tail],error

    def contexts(self,u,limit=64):
        paths=[]
        for path,error in self.paths(u):
            if len(paths)==limit:
                return [([],"path_limit")]
            paths.append((path,error))
        return paths

    def resolve(self,u,x,path=(),error=None,steps=(),seen=()):
        if error:
            return result(error,list(steps))
        x=(x or "").strip()
        ms=literal(x)
        if ms is not None:
            return result("literal" if not steps else "bound",list(steps),ms)
        if not re.fullmatch(NAME,x):
            return result("expression" if x else "missing",list(steps))
        if len(seen)>=24 or (u.name,x) in seen:
            return result("cycle",list(steps))
        seen=(*seen,(u.name,x))
        root,_,field_name=x.partition(".")
        var=u.variables.get(root)
        target=u
        if var is None:
            if field_name:
                defs=self.defs.get(root,[])
                if len(defs)>1:
                    return result("ambiguous_scope",list(steps))
                if len(defs)!=1 or defs[0].kind not in ("data_block","global"):
                    return result("external",list(steps))
                target=defs[0]
                x=field_name
            else:
                choices=[v for v in self.all() if v.kind=="global" and x in v.variables]
                if len(choices)!=1:
                    return result("ambiguous_global" if choices else "external",list(steps))
                target=choices[0]
            var=target.variables.get(x.split(".")[0])
        if not var or var["kind"]=="duplicate":
            return result("unknown_declaration",list(steps))
        if target.kind in ("global","data_block"):
            prefixes=[".".join(x.split(".")[:i+1]) for i in range(x.count(".")+1)]
            for key in [target.name+"."+p for p in prefixes]+prefixes:
                if self.writers.get(key):
                    return result("runtime_write",[*steps,dict(action="write",**self.writers[key][0])])
        if target.kind=="data_block" and x in target.writes:
            writes=target.writes[x]
            if len(writes)!=1:
                return result("conflicting_initializers",list(steps))
            text,loc=writes[0]
            return result("db_initial" if literal(text) is not None else "expression",
                          [*steps,dict(action="initialize",**loc)],literal(text))
        if "." in x:
            return result("unsupported_field",list(steps))
        if target.writes.get(x) or var["type"] not in ("time","iec_time"):
            return result("runtime_write" if x in target.writes else "unsupported_type",list(steps))
        if var["kind"]=="var_input" and path:
            caller,call=path[0]
            remaining=(*steps,dict(action="pass",instance=call["instance"],formal=x,**call["loc"]))
            if call["actual"] is None or x not in call["actual"]:
                return result("missing_actual",list(remaining))
            return self.resolve(caller,call["actual"][x],path[1:],steps=remaining,seen=seen)
        if var["kind"] in ("var_in_out","var_external","var_temp","var_output"):
            return result("mutable",list(steps))
        if var["value"] is None:
            return result("unbound",list(steps))
        action="constant" if var["kind"]=="constant" else "initial"
        r=self.resolve(target,var["value"],path,steps=(*steps,dict(action=action,**var["loc"])),seen=seen)
        if r["ms"] is not None and action=="initial":
            r["status"]="initial"
        return r

    def timers(self):
        for u in self.all():
            timers=[t for t in u.calls if t["type"] in ("ton","tof")]
            if not timers:
                continue
            for path,error in self.contexts(u):
                for call in timers:
                    x=(call["actual"] or {}).get("pt")
                    origin=self.resolve(u,x,path,error)
                    yield dict(**call["loc"],name=call["instance"],timer=call["type"],
                               route=[dict(instance=t["instance"],**t["loc"]) for _,t in path],
                               term=x if x and re.fullmatch(NAME,x) else None,**origin)
