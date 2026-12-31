"""Local TwinCAT change windows. No project code is imported or executed."""
from functools import lru_cache
from itertools import product
import re
from xml.etree import ElementTree as ET

NAME = r"[a-zA-Z_]\w*(?:(?:\.\w+)|(?:\[[\w.]+\]))*"
ATOM = rf"(?:{NAME}|-?\d+)"
CMP = ("<", "<=", "=", "<>", ">=", ">")
TIME = (1,2,5,10,20,25,30,40,50,60,75,80,100,125,150,200,250,300,400,500,600,750,800,
        1000,1500,2000,2500,3000,4000,5000,6000,7500,8000,10000,15000,20000,30000,45000,
        60000,90000,120000,180000,240000,300000,600000,900000,1200000,1800000,3600000)
WIDTH = {"bool":5, "compare":3, "time":2, "edge":5}
TIMER = re.compile(r"\bT(?:IME)?#([1-9]\d{0,6})(MS|S|M|H)\b",re.I)
TOP = re.compile(r"<(ST|Declaration)>\s*<!\[CDATA\[(.*?)\]\]>\s*</\1>",re.S)
SKIP = re.compile(r"//[^\r\n]*|\(\*.*?\*\)|'(?:\$'|[^'])*'|\"[^\"]*\"|\{[^}]*\}",re.S)
GATE = re.compile(r"(?:IF|ELSIF|WHILE)\s+(.+?)\s+(?:THEN|DO)(?:\s*;)?",re.I)
ASSIGN = re.compile(rf"(?:{NAME}\s*(?::\s*BOOL\s*)?|{NAME}\s*=>\s*{NAME}\s*):=\s*(.+?)\s*;",re.I)


def boolean(text):
    words = text.upper().split()
    seq = []
    while words:
        inv = words[0]=="NOT"
        if inv:
            words.pop(0)
        if not words or not re.fullmatch(NAME,words[0]) or words[0] in ("NOT","AND","OR","XOR"):
            return None
        atom = words.pop(0)
        if atom in ("TRUE","FALSE") and (seq or words or inv):
            return None
        seq.append((inv,atom))
        if not words:
            return seq if len(seq)<=7 and len(set(x[1] for x in seq[::2]))==len(seq[::2]) else None
        if len(words)<2 or words[0] not in ("AND","OR","XOR"):
            return None
        seq.append(words.pop(0))


@lru_cache(32768)
def parse_atom(text, kind):
    """Return a typed, canonical description or None for unsupported grammar."""
    if kind=="time":
        m = TIMER.fullmatch(text)
        if m:
            ms = int(m[1])*{"MS":1,"S":1000,"M":60000,"H":3600000}[m[2].upper()]
            return ms if 0<ms<=3600000 else None
    if kind=="edge":
        return text.upper() if text.upper() in ("R_TRIG","F_TRIG") else None
    if kind=="compare":
        m = re.fullmatch(rf"({NAME})\s*(<=|>=|<>|<|>|=)\s*({ATOM})",text.upper())
        if m and m[1]!=m[3] and not {m[1],m[3]} & {"TRUE","FALSE"}:
            if m[3].lstrip("-").isdigit() and abs(int(m[3]))>1000000:
                return None
            return m.groups()
    if kind=="bool":
        return boolean(text)


def span(line):
    times = list(TIMER.finditer(line))
    if len(times)==1 and re.search(r":=\s*$",line[:times[0].start()]):
        return "time",times[0].span()
    edge = re.fullmatch(rf"{NAME}\s*:\s*(R_TRIG|F_TRIG)\s*;",line,re.I)
    if edge:
        return "edge",edge.span(1)
    m = GATE.fullmatch(line) or ASSIGN.fullmatch(line)
    if m:
        for kind in ("compare","bool"):
            if (kind=="bool" and not GATE.fullmatch(line) and not re.search(
                    r"\b(?:TRUE|FALSE|BOOL|NOT|AND|OR|XOR)\b",line,re.I)
                    and not re.search(r"(?:^|\.)[bx][A-Z_]",line)):
                continue
            if parse_atom(m[1],kind):
                return kind,m.span(1)


@lru_cache(128)
def scan(raw):
    if len(raw)>260000 or b"<!" in raw.replace(b"<![CDATA[",b"").replace(b"<!--",b""):
        raise ValueError("size or declarations")
    root = ET.fromstring(raw)
    if root.tag!="TcPlcObject":
        raise ValueError("container")
    text = raw.decode("utf-8")
    sites = []
    for region in TOP.finditer(text):
        body = region[2]
        masked = SKIP.sub(lambda m:re.sub(r"[^\n\r]"," ",m[0]),body)
        cursor = region.start(2)
        for line in masked.splitlines(keepends=True):
            fragment = line.strip()
            item = span(fragment)
            if item:
                kind,(i,j) = item
                offset = cursor+len(line)-len(line.lstrip())
                start,end = offset+i,offset+j
                if parse_atom(text[start:end],kind) and text[start:end]==fragment[i:j]:
                    sites.append(dict(kind=kind, line=text.count("\n",0,start)+1,
                                      start=start,end=end,old=text[start:end],
                                      prefix=fragment[:i],suffix=fragment[j:]))
            cursor += len(line)
    return tuple(sites)


def window(raw, kind, index):
    size = WIDTH[kind]
    return [s for s in scan(raw) if s["kind"]==kind][index*size:(index+1)*size]


def options(text,kind):
    old = parse_atom(text,kind)
    if kind=="time":
        return [f"T#{n}ms" for n in TIME if n!=old]
    if kind=="edge":
        return ["F_TRIG" if old=="R_TRIG" else "R_TRIG"]
    if kind=="bool":
        if text.upper() in ("TRUE","FALSE"):
            return ["FALSE" if text.upper()=="TRUE" else "TRUE"]
        out = []
        for m in re.finditer(rf"(?:NOT\s+)?{NAME}",text,re.I):
            key = m[0].upper()
            if key in ("AND","OR","XOR"):
                changes = [k for k in ("AND","OR","XOR") if k!=key]
            else:
                changes = [m[0].split()[-1] if key.startswith(("NOT ","NOT\t")) else "NOT "+m[0]]
            out.extend(text[:m.start()]+v+text[m.end():] for v in changes)
        return out
    a,op,b = old
    right = [b]
    if b.lstrip("-").isdigit():
        z = int(b)
        right += [str(i) for i in sorted({z-1,z+1,-1,0,1,2,3,5,10,100}) if i!=z and abs(i)<=1000000]
    name = text[:len(a)]
    return [f"{name} {rel} {rhs if rhs!=b else text[-len(b):]}" for rhs in right
            for rel in CMP if rel!=op or rhs!=b]


def mutate(raw,site,value):
    """Change only the specified token range in the complete XML file."""
    if value not in options(site["old"],site["kind"]):
        raise ValueError("Edit outside grammar")
    text = raw.decode()
    if text[site["start"]:site["end"]]!=site["old"]:
        raise ValueError("Stale base")
    return (text[:site["start"]]+value+text[site["end"]:]).encode()


@lru_cache(4096)
def inputs(old,kind):
    atom = parse_atom(old,kind)
    if kind=="time":
        # Sustained enable from a rising edge. Boundary probes cover all interval classes.
        return tuple(sorted({0,*(n for k in (*TIME,atom) for n in (k-1,k,k+1))}))
    if kind=="edge":
        return ("00","01","10","11")
    if kind=="compare":
        if not atom[2].lstrip("-").isdigit():
            return ((0,1),(0,0),(1,0))
        cuts = [int(atom[2])]+[int(parse_atom(k,kind)[2]) for k in options(old,kind)]
        return tuple(sorted({n for q in cuts for n in (q-1,q,q+1)}))
    n = 0 if old.upper() in ("TRUE","FALSE") else len(atom[::2])
    return tuple("".join(bits) for bits in product("01",repeat=n))


def simulate(text,kind,x):
    """Output at the statement boundary, with independent operands in source order."""
    a = parse_atom(text,kind)
    if kind=="time":
        return int(x>=a)
    if kind=="edge":
        return int(x==("01" if a=="R_TRIG" else "10"))
    if kind=="compare":
        left,right = x if isinstance(x,(tuple,list)) else (x,int(a[2]))
        return int({"<":left<right,"<=":left<=right,"=":left==right,"<>":left!=right,
                    ">":left>right,">=":left>=right}[a[1]])
    if not x:
        return int(text.upper()=="TRUE")
    bits = [int(k)^int(tok[0]) for k,tok in zip(x,a[::2],strict=True)]
    ops = a[1::2]
    for op in ("AND","XOR","OR"):
        while op in ops:
            i = ops.index(op)
            v,w = bits[i:i+2]
            bits[i:i+2] = [v&w if op=="AND" else v^w if op=="XOR" else v|w]
            ops.pop(i)
    return bits[0]


@lru_cache(8192)
def outputs(old,kind,value):
    return tuple(simulate(value,kind,x) for x in inputs(old,kind))


def choices(site):
    old,k = site["old"],site["kind"]
    return [v for v in options(old,k) if parse_atom(v,k)
            and outputs(old,k,v)!=outputs(old,k,old)]


def catalog(sites):
    return [(i,value) for i,s in enumerate(sites) for value in choices(s)]


def snapshot(sites):
    return tuple(outputs(s["old"],s["kind"],s["old"]) for s in sites)


def reread(raw, edited, sites, action):
    """Reparse full file. Return behavior calculated from disk, not the proposed action."""
    i,value = action
    labels = {s["line"]:s for s in scan(edited)}
    actual = [labels[s["line"]] for s in sites]
    hit = actual[i]
    buf = edited.decode()
    restored = (buf[:hit["start"]]+sites[i]["old"]+buf[hit["end"]:]).encode()
    if (restored!=raw or hit["old"]!=value or any(s["kind"]!=v["kind"]
            or s["prefix"]!=v["prefix"] or s["suffix"]!=v["suffix"] for s,v in zip(sites,actual))):
        raise ValueError("Unexpected byte or statement change")
    return tuple(outputs(s["old"],s["kind"],a["old"]) for s,a in zip(sites,actual,strict=True))
