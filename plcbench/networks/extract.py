"""Extract ordered, explicitly wired block pairs from ST. Unsupported expressions fail closed."""
from collections import Counter
import re
import xml.etree.ElementTree as ET

from ..core.data import dump, sha

IDENT = r"[a-z_][a-z_0-9]*"
KINDS = ("ton", "tof", "r_trig", "f_trig")
TOKEN = re.compile(IDENT + r"(?:\." + IDENT + r")*|[()&]")
OPS = {"or": 1, "xor": 2, "and": 3, "&": 3}
JUMP = re.compile(r"\b(if|else|elsif|then|end_if|case|end_case|for|while|repeat|return|jump|exit|goto|until)\b")


def units(raw, ext):
    if len(raw) > 2_000_000 or b"<!DOCTYPE" in raw.upper():
        raise ValueError("size_or_dtd")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if ext == "tcpou":
        root = ET.fromstring(text)
        for node in root.iter():
            if node.tag.split("}")[-1] != "POU":
                continue
            dec = node.find("Declaration")
            body = node.find("Implementation/ST")
            if dec is not None and body is not None and dec.text and body.text:
                yield dec.text + "\n" + body.text
        return
    parts = re.split(r"(?im)(?=^[ \t]*(?:function_block|function|program)\s+\w+)", text)
    yield from (p for p in parts if p.strip())


def duration(s):
    if not re.match(r"^(?:time|t)#", s):
        raise ValueError("dynamic_pt")
    s = re.sub(r"^(?:time|t)#", "", s, count=1)
    parts = re.findall(r"(\d+)(ms|s|m|h)", s.replace("_", ""))
    if not parts or "".join(a+b for a, b in parts) != s.replace("_", ""):
        raise ValueError("dynamic_pt")
    ms = sum(int(n)*{"ms": 1, "s": 1000, "m": 60000, "h": 3600000}[unit] for n, unit in parts)
    if ms > 86400000:
        raise ValueError("long_pt")
    return ms


def boolean(s, wires, ports):
    tokens = TOKEN.findall(s)
    if len(tokens) > 96 or "".join(tokens) != re.sub(r"\s+", "", s):
        raise ValueError("expression")
    pos = 0

    def expr(prec):
        nonlocal pos
        if pos == len(tokens):
            raise ValueError("expression")
        token = tokens[pos]
        pos += 1
        if token == "(":
            value = expr(0)
            if tokens[pos:pos+1] != [")"]:
                raise ValueError("expression")
            pos += 1
        elif token == "not":
            value = ["not", expr(4)]
        elif token in ("true", "false"):
            value = ["literal", int(token == "true")]
        elif token in wires:
            value = ["q", wires[token]]
        elif token == ")" or token in OPS or token in ("mod", "div"):
            raise ValueError("expression")
        else:
            value = ["port", ports.setdefault(token, len(ports))]
        while pos < len(tokens) and OPS.get(tokens[pos], -1) >= prec:
            op = tokens[pos]
            pos += 1
            value = ["and" if op == "&" else op, value, expr(OPS[op]+1)]
        return value

    tree = expr(0)
    if pos != len(tokens):
        raise ValueError("expression")
    return tree


def params(text, kind):
    data = {}
    for arg in text.split(","):
        m = re.fullmatch(r"\s*(\w+)\s*(:=|=>)\s*(.*?)\s*", arg, re.S)
        if not m or m[1] in data:
            raise ValueError("arguments")
        key, op, val = m.groups()
        if key not in ("pt", "in", "clk", "q", "et") or (key in ("q", "et")) != (op == "=>"):
            raise ValueError("arguments")
        data[key] = val
    timer = kind in ("ton", "tof")
    if not ("in" if timer else "clk") in data or (timer and "pt" not in data):
        raise ValueError("arguments")
    if ("clk" if timer else "in") in data or (not timer and "pt" in data):
        raise ValueError("arguments")
    pt = duration(data["pt"]) if timer else 0
    return dict(kind=kind, pt=pt, expr=data["in" if timer else "clk"], alias=data.get("q"))


def linked(tree):
    return tree == ["q", 0] or any(linked(t) for t in tree[1:] if isinstance(t, list))


def networks(unit, log, parse_call=params):
    def spaces(m):
        return "".join("\n" if c == "\n" else " " for c in m[0])

    src = re.sub(r"(?s)\(\*.*?\*\)|//[^\n]*|'(?:[^']|'')*'|\{[^}]*\}", spaces, unit.lower())
    if "(*" in src or "*)" in src:
        log["comment"] += 1
        return
    types = {}
    for decl in re.finditer(r"\b(" + IDENT + r"(?:\s*,\s*" + IDENT +
                            r")*)\s*:\s*(?:\w+\.)?(ton|tof|r_trig|f_trig)\b", src):
        for name in decl[1].split(","):
            types[name.strip()] = decl[2]
    log["declared"] += len(types)
    if len(types) < 2:
        return
    # The calls considered here must terminate in a semicolon, with no nested statement.
    calls = []
    for m in re.finditer(r"(?<![\w.])(" + IDENT + r")\s*\(([^;]{1,2048}?)\)\s*;", src):
        if m[1] not in types:
            continue
        log["calls"] += 1
        try:
            rec = parse_call(m[2], types[m[1]])
            calls.append((m, rec))
        except ValueError as e:
            log[str(e)] += 1
    for j, (b, last) in enumerate(calls):
        for a, first in reversed(calls[:j]):
            between = src[a.end():b.start()]
            if JUMP.search(between) or len(between) > 4096:
                break
            if a[1] == b[1]:
                break
            if not any(z["kind"] in ("ton", "tof") for z in (first, last)):
                continue
            if re.search(r"\b(?:" + a[1] + "|" + b[1] + r")\s*(?:\(|(?:\.\w+)?\s*:=)", between):
                continue
            wires = {a[1]+".q": 0, b[1]+".q": 1}
            if first["alias"] and re.fullmatch(IDENT, first["alias"]):
                if not re.search(r"\b"+first["alias"]+r"\s*(?::=|=>)", between):
                    wires[first["alias"]] = 0
            ports = {}
            try:
                left = boolean(first["expr"], {a[1]+".q": 0, b[1]+".q": 1}, ports)
                right = boolean(last["expr"], wires, ports)
                if not linked(right):
                    log["no_edge"] += 1
                    continue
                if len(ports) > 6:
                    raise ValueError("wide")
            except ValueError as e:
                log[str(e)] += 1
                continue
            net = dict(ports=len(ports), blocks=[[first["kind"], first["pt"], left],
                                                [last["kind"], last["pt"], right]])
            yield dict(net=net, key=sha(dump(net).encode())[:20],
                       lines=[src.count("\n", 0, m.start())+1 for m in (a, b)],
                       span=sha(unit[a.start():b.end()].encode()),
                       alias=bool(first["alias"] in wires and first["alias"] in TOKEN.findall(last["expr"])))


def extract(raw, ext, parse_call=params):
    log, seen, pairs = Counter(), set(), []
    try:
        for unit_no, unit in enumerate(units(raw, ext)):
            for pair in networks(unit, log, parse_call):
                if pair["key"] not in seen and len(pairs) < 3:
                    pairs.append(dict(pair, unit=unit_no))
                    seen.add(pair["key"])
    except (UnicodeError, ValueError, ET.ParseError) as e:
        return [], {type(e).__name__: 1}
    return pairs, dict(log)
