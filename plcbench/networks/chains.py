"""Conservative ordered slices, including fan-in, feedback and shared parametric presets."""
from collections import Counter
from decimal import Decimal
from itertools import combinations
import re
from xml.etree.ElementTree import ParseError

from ..core.data import dump, sha
from .extract import IDENT, JUMP, boolean, duration, params, units

NAME = IDENT + r"(?:\." + IDENT + r")*"
DECL = re.compile(r"\b(" + IDENT + r"(?:\s*,\s*" + IDENT +
                  r")*)\s*:\s*(?:\w+\.)?(ton|tof|r_trig|f_trig)\b")
MASK = re.compile(r"""(?s)\(\*.*?\*\)|//[^\n]*|'(?:[^']|'')*'|"(?:[^"]|"")*"|\{[^}]*\}""")
COPY = re.compile(r"(?<![\w.])(" + IDENT + r")\s*:=\s*(" + IDENT + r")\.q\s*;")


def signature(net):
    return sha(dump(net).encode())[:20]


def shape(net):
    return signature(dict(net, blocks=[[k, None, t] for k, _, t in net["blocks"]]))


def preset(text):
    if re.fullmatch(NAME, text):
        return text
    m = re.fullmatch(r"(?:time|t)#(\d+(?:\.\d{1,6})?)(ms|s|m|h|d)", text)
    if not m:
        return duration(text)
    ms = Decimal(m[1]) * {"ms": 1, "s": 1000, "m": 60000, "h": 3600000, "d": 86400000}[m[2]]
    if ms != int(ms) or ms > 86400000:
        raise ValueError("invalid_time")
    return int(ms)


def parse_args(text, kind):
    args = []
    value = None
    enabled = False
    for part in text.split(","):
        if re.fullmatch(r"\s*en\s*:=\s*true\s*", part) and not enabled:
            enabled = True
            continue
        match = re.fullmatch(r"\s*pt\s*:=\s*(.*?)\s*", part, re.S)
        if match:
            value = preset(match[1])
            args.append("pt:=t#1ms")
        else:
            args.append(part)
    rec = params(",".join(args), kind)
    if value is not None:
        rec["pt"] = value
    return rec


def refs(tree):
    if tree[0] == "q":
        yield tree[1]
    for t in tree[1:]:
        if isinstance(t, list):
            yield from refs(t)


def sources(calls, i, src):
    """Inputs depend on current outputs of preceding stages or prior outputs of later ones."""
    wires = {a[0][1]+".q": j for j, a in enumerate(calls)}
    use = calls[i][0].start()
    copied = set()
    for j, (call, rec) in enumerate(calls[:i]):
        middle = src[call.end():use]
        alias = rec["alias"]
        if alias and re.fullmatch(IDENT, alias) and not re.search(
                r"\b"+alias+r"\s*:=|=>\s*"+alias+r"\b", middle):
            wires[alias] = j
        for m in COPY.finditer(middle):
            name = m[1]
            if m[2] != call[1] or name in {a[0][1] for a in calls}:
                continue
            if not re.search(r"\b"+name+r"\s*:=|=>\s*"+name+r"\b", middle[m.end():]):
                wires[name] = j
                copied.add(name)
    return wires, copied


def project(calls, src, *, bindings=None):
    if not any(r["kind"] in ("ton", "tof") for _, r in calls):
        raise ValueError("no_timer")
    if len({m[1] for m, _ in calls}) != len(calls):
        raise ValueError("repeated")
    for call, _ in calls:
        # Reject intervening invocations or direct instance writes, including unsupported calls.
        pattern = r"(?<![\w.])"+call[1]+r"\s*(?:\(|(?:\.\w+)?\s*:=)"
        if len(re.findall(pattern, src[calls[0][0].start():calls[-1][0].end()])) != 1:
            raise ValueError("instance_write")
    ports, names, blocks, routes = {}, {}, [], []
    for i, (m, rec) in enumerate(calls):
        pt = rec["pt"]
        if isinstance(pt, str):
            pt = names.setdefault(pt, "p"+str(len(names)))
        wires, copied = sources(calls, i, src)
        tree = boolean(rec["expr"], wires, ports)
        if len(ports) > 6:
            raise ValueError("wide")
        if copied.intersection(re.findall(NAME, rec["expr"])):
            routes.append(i)
        blocks.append([rec["kind"], pt, tree])
    ancestors = {len(calls)-1}
    for i in reversed(range(len(calls))):
        if i in ancestors:
            ancestors.update(j for j in refs(blocks[i][2]) if j < i)
    if len(ancestors) != len(calls):
        raise ValueError("no_path")
    if bindings is not None:
        bindings.update(ports=list(ports), timers=names)
    return dict(blocks=blocks, ports=len(ports)), routes


def slices(unit, log, *, annotate=None):
    src = MASK.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), unit.lower())
    if "(*" in src or "*)" in src:
        log["comment"] += 1
        return
    types = {name.strip(): m[2] for m in DECL.finditer(src) for name in m[1].split(",")}
    if len(types) < 2:
        log["few_declarations"] += 1
        return
    if len(types) > 256:
        log["declaration_limit"] += 1
        return
    pattern = re.compile(r"(?<![\w.])("+"|".join(sorted(types))+r")\s*\(([^;]{1,2048}?)\)\s*;")
    recent = []
    for m in pattern.finditer(src):
        try:
            rec = parse_args(m[2], types[m[1]])
        except ValueError as e:
            log[str(e)] += 1
            continue
        recent = [(a, r) for a, r in recent[-8:] if m.start()-a.end() <= 4096 and
                  not JUMP.search(src[a.end():m.start()])]
        for count in (2, 1):
            for before in combinations(recent, count):
                calls = [*before, (m, rec)]
                try:
                    bindings = {}
                    net, routes = project(calls, src, bindings=bindings)
                except ValueError as e:
                    log[str(e)] += 1
                    continue
                detail = {} if annotate is None else {"context": annotate(src, calls, bindings)}
                yield dict(**detail, key=signature(net), topology=shape(net), net=net, width=count+1,
                           symbolic=any(isinstance(pt, str) for _, pt, _ in net["blocks"]),
                           copied=routes, lines=[src.count("\n", 0, c.start())+1 for c, _ in calls],
                           span=sha(unit[calls[0][0].start():m.end()].encode()))
        recent.append((m, rec))


def extract_plus(raw, ext, *, annotate=None):
    log, seen, cap, matches = Counter(), set(), Counter(), []
    try:
        for no, unit in enumerate(units(raw, ext)):
            for sample in slices(unit, log, annotate=annotate):
                k, category = sample["key"], (sample["width"], sample["symbolic"])
                if k in seen or cap[category] >= 3:
                    continue
                seen.add(k)
                cap[category] += 1
                matches.append(dict(sample, unit=no))
    except (UnicodeError, ParseError, ValueError) as e:
        return [], {type(e).__name__: 1}
    return matches, dict(log)


def instantiate(net):
    seen = set()
    for params_ms in ((40, 40, 40), (20, 60, 40), (60, 20, 40)):
        blocks = [[k, params_ms[int(pt[1:])] if isinstance(pt, str) else pt, tree]
                  for k, pt, tree in net["blocks"]]
        value = dict(net, blocks=blocks)
        kid = signature(value)
        if kid not in seen:
            seen.add(kid)
            yield kid, value
