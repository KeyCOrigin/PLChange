"""Import explicitly declared PLCopen textual bodies only. Never emit untrusted source."""
from collections import Counter
import re
from xml.etree import ElementTree as ET

from .chains import extract_plus
from .extract import IDENT
from .reachable import binding


def plcopen(raw):
    if len(raw)>2_000_000 or b"<!DOCTYPE" in raw.upper() or b"\0" in raw:
        raise ValueError("Unsafe markup")
    root = ET.fromstring(raw.decode("utf-8-sig"))
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    for pou in root.iter("pou"):
        body,interface = pou.find("body/ST"),pou.find("interface")
        if body is None or interface is None:
            continue
        decl = []
        for group in interface:
            if group.tag not in ("inputVars","outputVars","localVars","inOutVars"):
                continue
            header = {"inputVars":"VAR_INPUT","outputVars":"VAR_OUTPUT","inOutVars":"VAR_IN_OUT"}.get(group.tag,"VAR")
            if group.get("constant") in ("true","1"):
                header += " CONSTANT"
            if group.get("retain") in ("true","1"):
                header += " RETAIN"
            decl.append(header)
            for v in group.findall("variable"):
                name = v.get("name","")
                t = v.find("type")
                if not re.fullmatch(IDENT,name.lower()) or t is None or len(t)!=1:
                    continue
                kind = t[0].get("name","") if t[0].tag=="derived" else t[0].tag
                if kind.lower() not in ("r_trig","f_trig","ton","tof","bool","time"):
                    continue
                val = v.find("initialValue/simpleValue")
                value = val.get("value","") if val is not None else ""
                init = " := "+value if re.fullmatch(r"[\dA-Za-z#_.]+",value) else ""
                decl.append(f"{name} : {kind}{init};")
            decl.append("END_VAR")
        yield "\n".join(decl)+"\n"+"".join(body.itertext())


def extract(raw,ext):
    if ext!="xml":
        return extract_plus(raw,ext,annotate=binding)
    matches,log,seen,cap = [],Counter(),set(),Counter()
    try:
        for i,unit in enumerate(plcopen(raw)):
            ms,stats = extract_plus(unit.encode(),"st",annotate=binding)
            log.update(stats)
            for m in ms:
                cat = (m["width"],m["symbolic"])
                if m["key"] in seen or cap[cat]>=3:
                    continue
                cap[cat]+=1
                seen.add(m["key"])
                matches.append(dict(m,unit=i))
    except (UnicodeError,ValueError,ET.ParseError) as exc:
        return [],{type(exc).__name__:1}
    return matches,dict(log)
