"""Conservative source bindings. Unknown boundary signals are explicitly relaxed."""
from functools import lru_cache
import re

from .chains import DECL, COPY, parse_args, preset
from .extract import IDENT, JUMP
from ..verification.interval import tick
from ..verification.retest import clocks


def constants(src):
    resolved = {}
    for region in re.finditer(r"\bvar(?:_global)?\s+constant\b(.*?)\bend_var\b",src,re.S):
        for m in re.finditer(r"\b("+IDENT+r")\s*:\s*(time|bool)\s*:=\s*([^;]+);",region[1]):
            name, kind, value = m[1], m[2], m[3].strip()
            try:
                v = preset(value) if kind=="time" else {"true":True,"false":False}[value]
            except (KeyError,ValueError):
                continue
            if not isinstance(v,str) and len(re.findall(r"\b"+name+r"\s*:(?!=)",src))==1:
                resolved[name] = v
    return resolved


def binding(src,calls,names):
    c = constants(src)
    times = {p:c[s] for s,p in names["timers"].items() if type(c.get(s)) is int}
    types = {n.strip():m[2] for m in DECL.finditer(src) for n in m[1].split(",")}
    a, z = calls[0][0].start(),calls[-1][0].end()
    rules = []
    for port in names["ports"]:
        if type(c.get(port)) is bool:
            rules.append(dict(kind="constant",value=int(c[port])))
            continue
        # A scalar assigned from one selected stage *after* its first use this scan.
        if re.fullmatch(IDENT,port):
            uses = re.findall(r"\b"+port+r"\s*:=|=>\s*"+port+r"\b",src)
            copies = [m for m in COPY.finditer(src) if m[1]==port]
            refs = [m[1] for m,_ in calls]
            if len(copies)==len(uses)==1 and copies[0][2] in refs:
                m = copies[0]
                stage = refs.index(m[2])
                end = calls[stage][0].end()
                if (m.start()>=end and not JUMP.search(src[a:max(z,m.end())]) and
                        len(re.findall(r"\b"+m[2]+r"\s*\(",src))==1 and
                        re.search(r"\b"+port+r"\s*:\s*bool\s*;",src) and
                        not re.search(r"\b(?:retain|var_in_out|var_temp)\b",src)):
                    rules.append(dict(kind="previous",stage=stage))
                    continue
        # A directly referenced, preceding, omitted block with its own unknown driver.
        name = port[:-2] if port.endswith(".q") else ""
        if name in types:
            ms = list(re.finditer(r"(?<![\w.])"+name+r"\s*\(([^;]{1,2048}?)\)\s*;",src))
            if (len(ms)==1 and ms[0].end()<=a and not JUMP.search(src[ms[0].end():z])
                    and not re.search(r"\b"+name+r"(?:\.\w+)?\s*:=",src)):
                try:
                    rec = parse_args(ms[0][1],types[name])
                    pt = rec["pt"]
                    pt = c.get(pt) if isinstance(pt,str) else pt
                    if type(pt) is int:
                        rules.append(dict(kind="driver",block=types[name],pt=pt))
                        continue
                except ValueError:
                    pass
        direct = (re.fullmatch(IDENT,port) and
                  any(re.search(r"\b"+port+r"\s*:\s*bool\b",m[1]) for m in
                      re.finditer(r"\bvar_input\b(.*?)\bend_var\b",src,re.S)) and
                  not re.search(r"\b"+port+r"\s*:=|=>\s*"+port+r"\b",src))
        rules.append(dict(kind="input" if direct else "relaxed"))
    return dict(times=times,ports=rules)


def resolve(net,context):
    return dict(net,blocks=[[k,context["times"].get(pt,pt),expr] for k,pt,expr in net["blocks"]])


@lru_cache(maxsize=4096)
def driver(kind,pt,period,target):
    """One common driving sequence for the complete family of single-shift clocks."""
    ts = list(clocks([period*i for i in range(len(target))]))
    frontier = {(None,)*len(ts):""}
    for i, bit in enumerate(target):
        nxt = {}
        for states,path in frontier.items():
            for x in (0,1):
                updated = []
                for s,t in zip(states,ts,strict=True):
                    if kind in ("ton","tof"):
                        v,y = tick(kind.upper(),pt,s,x,t[i]-t[i-1] if i else 0)
                    elif kind in ("r_trig","f_trig"):
                        v = x if kind=="r_trig" else 1-x
                        y = int(v and not s)
                    else:
                        raise ValueError("Unsupported driver")
                    if bit!=y:
                        break
                    updated.append(v)
                else:
                    nxt.setdefault(tuple(updated),path+str(x))
        frontier = nxt
        if not frontier:
            return None
    return min(frontier.values())


def admit(context,job,versions):
    """Check the projected port history for each candidate reset and clock."""
    witness = {}
    for i,rule in enumerate(context["ports"]):
        target = tuple((word >> i)&1 for word in job["signals"])
        if rule["kind"]=="driver":
            path = driver(rule["block"],rule["pt"],job["times"][1],target)
            if path is None:
                return False,dict(port=i,reason="no_common_driver")
            witness[str(i)] = path
        if rule["kind"]=="constant" and set(target)!={rule["value"]}:
            return False,dict(port=i,reason="literal")
        if rule["kind"]=="previous":
            for h,paths in enumerate(versions):
                for j,line in enumerate(paths):
                    for k,trace in enumerate(line):
                        words = (0,)+tuple((int(x)>>rule["stage"])&1 for x in trace[:-1])
                        if words!=target:
                            return False,dict(reason="previous",port=i,version=h,clock=j,mask_index=k,
                                              scan=next(t for t,(x,y) in enumerate(zip(target,words)) if x!=y))
    return True,witness
