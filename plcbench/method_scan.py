"""Recognize method-local TONs whose positive delay would require cross-call storage."""
import re
from .networks.callgraph import IDENT,cleaned,literal
from .networks.linked import xml

REGION=re.compile(r"\b(var|var_inst|var_stat)\b(.*?)\bend_var\b",re.S)
DECL=re.compile(r"\s*("+IDENT+r"(?:\s*,\s*"+IDENT+r")*)\s*:\s*(?:tc2_standard\.)?ton\s*")


def timers(decl):
    for region in REGION.finditer(cleaned(decl)):
        for text in region[2].split(";"):
            m=DECL.fullmatch(text)
            if m:
                for timer in m[1].split(","):
                    yield timer.strip(),region[1]


def inspect(raw,*,allow_clear=True):
    doc=xml(raw)
    for el in doc.iter():
        el.tag=el.tag.split("}")[-1]
    for pou in doc.iter("POU"):
        scope=pou.get("Name")
        globals_=dict(timers(pou.findtext("Declaration") or ""))
        main=cleaned(pou.findtext("Implementation/ST") or "")
        for method in pou.iter("Method"):
            tag=method.get("Name")
            code=cleaned(method.findtext("Implementation/ST") or "")
            local=dict(timers(method.findtext("Declaration") or ""))
            for k in sorted(set(local)|set(globals_)):
                pattern=r"(?<![\w.])"+re.escape(k)+r"\s*"
                read=list(re.finditer(pattern+r"\.\s*q\b",code))
                if not read:
                    continue
                scope_type=local.get(k,"fb")
                body=code if k in local else main
                calls=list(re.finditer(pattern+r"\(([^;]{1,4096})\)\s*;",body))
                status="other"
                ms=None
                active=[m for m in calls if not allow_clear or not (
                    re.fullmatch(r"\s*in\s*:=\s*false\s*",m[1]) and
                    re.match(r"\s*return\s*;",body[m.end():]))]
                if len(active)==1:
                    args=active[0][1]
                    preset=re.search(r"\bpt\s*:=\s*([^,()]+)",args)
                    ms=literal(preset[1]) if preset else None
                    if ms and re.search(r"\bin\s*:=",args):
                        status={"var":"stack_timeout","var_inst":"retained_method",
                                "var_stat":"shared_method","fb":"owner_feed"}[scope_type]
                yield dict(pou=scope,method=tag,timer=k,storage=scope_type,ms=ms,status=status,
                           read_lines=[1+code.count("\n",0,m.start()) for m in read],
                           call_lines=[1+body.count("\n",0,m.start()) for m in calls])
