"""Link global storage across instances. Unowned reads and foreign writes are never silent zeroes."""
from collections import defaultdict
import re

from .flatten import flatten,kind,walk,dependency,closure
from .flow import TIMED,expression,tokens
from .projection import project_cone


def prefixes(k):
    while k:
        yield k
        k=k.rpartition(".")[0]


class Shared:
    def __init__(self,p,fs,enabled=True):
        self.project=p
        self.fields={}
        self.short=defaultdict(list)
        self.qualified=set()
        self.writers=defaultdict(set)
        self.opaque=set()
        aliases=defaultdict(set)
        if not enabled:
            return
        for u in p.all():
            if u.kind!="global" or len(p.defs[u.name])!=1:
                continue
            if b"qualified_only" in fs[u.file].lower():
                self.qualified.add(u.name)
            for k,d in u.variables.items():
                name="$"+u.name+"."+k
                self.short[k].append(name)
                address=d.get("address","")
                if address and "*" not in address:
                    aliases[address].add(name)
                if address.startswith("%m") or d["kind"]=="duplicate":
                    self.opaque.add(name)
                init=d.get("value")
                self.fields[name]=dict(scope=d["kind"],type=kind(d),input=address.startswith("%i"),
                                       initial=expression(tokens(init)) if init else None)
        for group in aliases.values():
            if len(group)>1:
                self.opaque.update(group)
        for u in p.all():
            if u.kind=="global":
                continue
            for k in u.writes:
                name=self.bind(u,k)
                if name:
                    self.writers[name].add((u.file,u.name))
            # Alias escape through ADR / REF= cannot be accounted for as a local assignment.
            for k in re.findall(r"(?:\badr\s*\(|\bref=)\s*([a-z_][\w.]*)",u.src):
                name=self.bind(u,k)
                if name:
                    self.opaque.add(name)
        # Extra methods/actions are not in the ordered statement grammar.
        for path,raw in fs.items():
            if path.lower().endswith(".tcpou") and re.search(rb"<(?:Method|Action|Property)\b",raw):
                for k in re.findall(rb"([\w.]+)\s*:=|=>\s*([\w.]+)",raw.lower()):
                    name=(k[0] or k[1]).decode("ascii")
                    self.opaque.update(self.short.get(name,[]))
                    self.opaque.add("$"+name)

    def bind(self,u,k):
        head=k.split(".")[0]
        d=u.variables.get(head)
        if d and d["kind"]!="var_external":
            return None
        if "$"+k in self.fields and not d:
            return "$"+k
        found=self.short.get(k,[])
        if len(found)!=1:
            return None
        name=found[0]
        if d:
            if kind(u.variables.get(k,{}))!=self.fields[name]["type"]:
                return None
        elif name[1:].split(".")[0] in self.qualified:
            return None
        return name

    def local(self,u,ns=""):
        raw=flatten(self.project,u)
        scopes={"":u}
        for loc in raw["locations"].values():
            if loc["instance"]:
                scopes[loc["instance"]]=self.project.defs[loc["unit"]][0]
        def sym(k):
            if not k:
                return k
            for prefix in prefixes(k):
                if prefix in scopes and prefix!=k:
                    return self.bind(scopes[prefix],k[len(prefix)+1:]) or ns+k
            return self.bind(u,k) or ns+k
        def lower(node):
            if not isinstance(node,list):
                return node
            if node and node[0]=="id":
                return ["id",sym(node[1])]
            return [lower(v) for v in node]
        ops=lower(raw["ops"])
        for node in walk(ops):
            if node[0]!="branch":
                node[1]=sym(node[1])
            node[-1]=ns+node[-1]
        return dict(ops=ops,decl={ns+k:v for k,v in raw["decl"].items()}|self.fields,
                    stages={ns+k:v for k,v in raw["stages"].items()},
                    sites={ns+k:[ns+v for v in vs] for k,vs in raw["sites"].items()},
                    dynamic={sym(k) for k in raw["dynamic"]},
                    locations={ns+k:v for k,v in raw["locations"].items()})

    def candidates(self,p,*,allow_environment=False):
        g,carry,selectors,writers=dependency(p)
        included=defaultdict(set)
        for node in walk(p["ops"]):
            if node[0]=="set":
                loc=p["locations"][node[-1]]
                included[node[1]].add((loc["file"],loc["unit"]))
        seen=set()
        for sink in p["sites"]:
            cone=closure([sink],g)
            stages=cone & p["sites"].keys()
            if not any(p["stages"][k] in TIMED for k in stages) or frozenset(cone) in seen:
                continue
            seen.add(frozenset(cone))
            used=sorted(cone & self.fields.keys())
            env=[]
            decl=p["decl"].copy()
            info=dict(sink=sink,shared=used)
            try:
                for name in sorted(cone):
                    if any(x in p["dynamic"] or x in self.opaque for x in prefixes(name)):
                        raise ValueError("alias_or_dynamic")
                    for parent in list(prefixes(name))[1:]:
                        if parent in writers or parent in self.writers:
                            raise ValueError("aggregate_write")
                for k in used:
                    d=decl[k]
                    other=self.writers.get(k,set())-included[k]
                    if other:
                        info["outside"]=sorted(other)
                        raise ValueError("outside_writer")
                    if k not in writers and not d["input"] and d["scope"]!="constant":
                        env.append(k)
                        if not allow_environment or d["type"]!="bool":
                            raise ValueError("unowned_global")
                        decl[k]=dict(d,input=True)
                reg=None
                if len(stages)==1:
                    possible=sorted((carry&writers&cone)-stages,key=lambda v:(v not in selectors,v))
                    reg=next((v for v in possible if sink in closure([v],g) and
                              decl.get(v,{}).get("type") in ("bool","int") and
                              decl[v]["scope"] not in ("local","var_temp")),None)
                r=project_cone(dict(p,decl=decl),cone,carry,selectors,writers,reg,10)
                family=("wide" if len(stages)>4 else "blocks" if len(stages)>1 else
                        "register" if reg else "single")
                r["arcs"]={k:sorted(g[k]) for k in sorted(cone) if k in g}
                r["outputs"]=sorted(k for k in cone if decl.get(k,{}).get("scope")=="var_output")
                yield dict(r,**info,status="eligible",cohort=family,environment=env)
            except ValueError as exc:
                yield dict(**info,status=str(exc),environment=env)
