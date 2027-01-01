"""Discover declared external effects and conditionally replay point writes, never a live interface."""
from copy import deepcopy
from html.parser import HTMLParser
import json
import re
from .networks.catalog import xml,cleaned,IDENT
from .networks.callgraph import VARS,DECL
from .networks.flow import const


class Controls(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture=False
        self.actions=[]
        self.errors=0

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        self.capture=(tag=="script" and a.get("type")=="application/json" and
                      a.get("data-tchmi-target-attribute")=="data-tchmi-trigger")

    def handle_endtag(self,tag):
        if tag=="script":
            self.capture=False

    def handle_data(self,data):
        if not self.capture:
            return
        try:
            triggers=json.loads(data)
        except (ValueError,RecursionError):
            self.errors+=1
            return
        if not isinstance(triggers,list):
            self.errors+=1
            return
        for t in triggers:
            if not isinstance(t,dict) or not isinstance(t.get("actions"),list):
                continue
            for a in t["actions"]:
                if not isinstance(a,dict) or a.get("objectType")!="WriteToSymbol" or a.get("active") is not True:
                    continue
                v=a.get("value")
                if not isinstance(v,dict) or v.get("objectType")!="StaticValue" or type(v.get("value")) is not bool:
                    continue
                m=re.fullmatch(r"%s%("+IDENT+r")\.("+IDENT+r"\."+IDENT+r")%/s%",str(a.get("symbolExpression","")).lower())
                if m:
                    self.actions.append(dict(event=t.get("event"),endpoint=m[1],field="$"+m[2],
                                             kind="hmi",value=int(v["value"])))


def methods(raw,fields):
    for n in xml(raw).iter():
        if n.tag.split("}")[-1]!="Method":
            continue
        decl=cleaned(n.findtext("Declaration") or "")
        src=cleaned(n.findtext("Implementation/ST") or "")
        locals_={k.strip():d[2] for m in VARS.finditer(decl) for d in DECL.finditer(m[3])
                 for k in d[1].split(",")}
        inputs={k for m in VARS.finditer(decl) if m[1]=="var_input" for d in DECL.finditer(m[3])
                for k in d[1].split(",") if d[2]=="bool"}
        for k in fields:
            if k in locals_ or not re.search(r"(?<![\w.])"+re.escape(k)+r"\s*:=",src):
                continue
            match=re.fullmatch(r"\s*"+re.escape(k)+r"\s*:=\s*("+IDENT+r")\s*;\s*",src)
            simple=match and match[1] in inputs
            yield dict(kind="setter" if simple else "method_effect",field=k,method=n.get("Name"),
                       formal=match[1] if simple else None)


def inject(t,action,position):
    """Add a one-scan event; subsequent cycles keep the stored value until an explicit write."""
    m=deepcopy(t["model"])
    i=t["fields"].index(action["field"])
    if action["kind"] not in ("hmi","setter") or m["types"][i]!="bool" or i in m["ports"]:
        raise ValueError("not_a_storage_event")
    def port():
        idx=len(m["types"])
        m["types"].append("bool")
        m["first"].append(0)
        m["ports"].append(idx)
        return ["v",idx]
    strobe=port()
    value=const(action["value"],"bool") if action["kind"]=="hmi" else port()
    if len(m["ports"])>10 or position not in ("before","after"):
        raise ValueError("event_bounds")
    op=["if",[[strobe,[["set",i,value]]]],[]]
    m["ops"].insert(0 if position=="before" else len(m["ops"]),op)
    return m
